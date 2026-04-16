# cli.py
# Responsibility: CLI entry point for the Binance Futures Testnet Trading Bot.
#                 Parses arguments → validates → places order → prints rich output.
#
# Commands:
#   place       — place a MARKET or LIMIT order (supports --dry-run)
#   interactive — guided, prompt-based order flow

import io
import sys
from typing import Optional, NoReturn

# ── Windows stdout fix ───────────────────────────────────────────────────────
# Ensure stdout/stderr use UTF-8 on Windows so Rich output is not mis-encoded.
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

import typer
import httpx
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt, Confirm
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich import box

from bot.logging_config import get_logger
from bot.validators import validate_all
from bot.orders import place_order
from bot.client import BinanceAPIError

import utils.transport
import utils.session
# ── App & console setup ────────────────────────────────────────────────────────

app = typer.Typer(
    name="trading-bot",
    help="[bold cyan]Binance Futures Testnet[/bold cyan] — place MARKET and LIMIT orders from the CLI.",
    add_completion=False,
    rich_markup_mode="rich",
)

console = Console(force_terminal=True)
err_console = Console(stderr=True, force_terminal=True)
logger = get_logger(__name__)


# ── Shared helpers ─────────────────────────────────────────────────────────────

def _summary_table(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float],
) -> Table:
    """Build a Rich table showing the order request parameters.

    Args:
        symbol:     Trading pair symbol (e.g. ``"BTCUSDT"``).
        side:       Order side (``"BUY"`` or ``"SELL"``).
        order_type: Order type (``"MARKET"`` or ``"LIMIT"``).
        quantity:   Order quantity.
        price:      Limit price, or ``None`` for MARKET orders.

    Returns:
        A configured :class:`rich.table.Table` ready to be printed.
    """
    table = Table(box=box.SIMPLE_HEAVY, show_header=False, padding=(0, 2))
    table.add_column("Field", style="bold dim")
    table.add_column("Value", style="bold white")

    side_colour = "green" if side.upper() == "BUY" else "red"
    price_display = f"{price:,.2f}" if price is not None else "N/A (MARKET)"

    table.add_row("Symbol",     f"[cyan]{symbol.upper()}[/cyan]")
    table.add_row("Side",       f"[{side_colour}]{side.upper()}[/{side_colour}]")
    table.add_row("Order Type", f"[yellow]{order_type.upper()}[/yellow]")
    table.add_row("Quantity",   str(quantity))
    table.add_row("Price",      price_display)

    return table


def _result_table(result: dict) -> Table:
    """Build a Rich table showing the Binance order response fields.

    Args:
        result: Structured order result dict returned by :func:`place_order`.
                Expected keys: ``orderId``, ``symbol``, ``side``, ``type``,
                ``status``, ``executedQty``, ``avgPrice``.

    Returns:
        A configured :class:`rich.table.Table` ready to be printed.
    """
    table = Table(box=box.SIMPLE_HEAVY, show_header=False, padding=(0, 2))
    table.add_column("Field", style="bold dim")
    table.add_column("Value", style="bold white")

    status = result.get("status", "N/A")
    status_colour = "green" if status in ("FILLED", "NEW") else "yellow"

    avg_price = result.get("avgPrice", "0")
    try:
        avg_price_display = (
            f"{float(avg_price):,.4f}"
            if avg_price and float(avg_price) > 0
            else "[dim]Pending (LIMIT order not yet filled)[/dim]"
        )
    except (ValueError, TypeError):
        avg_price_display = str(avg_price)

    table.add_row("Order ID",     str(result.get("orderId", "N/A")))
    table.add_row("Symbol",       str(result.get("symbol", "N/A")))
    table.add_row("Side",         str(result.get("side", "N/A")))
    table.add_row("Type",         str(result.get("type", "N/A")))
    table.add_row("Status",       f"[{status_colour}]{status}[/{status_colour}]")
    table.add_row("Executed Qty", str(result.get("executedQty", "0")))
    table.add_row("Avg Price",    avg_price_display)

    return table


def _handle_order_errors(exc: Exception) -> NoReturn:
    """Print a colour-coded error panel for the given exception and exit.

    Handles :class:`BinanceAPIError`, :class:`httpx.TimeoutException`,
    :class:`httpx.ConnectError`, and any other unexpected exception type.
    Always raises :class:`typer.Exit` with code 1 — this function never
    returns normally.

    Args:
        exc: The exception that was caught during order placement.

    Raises:
        typer.Exit: Always, with exit code 1.
    """
    if isinstance(exc, BinanceAPIError):
        logger.error("Binance API error: %s", exc)
        console.print(Panel(
            f"[bold red]{exc}[/bold red]",
            title="[bold red]  API Error[/bold red]",
            border_style="red", padding=(1, 2),
        ))
    elif isinstance(exc, httpx.TimeoutException):
        logger.error("Network timeout: %s", exc)
        console.print(Panel(
            f"[bold red]Request timed out:[/bold red] {exc}",
            title="[bold red]  Network Timeout[/bold red]",
            border_style="red", padding=(1, 2),
        ))
    elif isinstance(exc, httpx.ConnectError):
        logger.error("Connection error: %s", exc)
        console.print(Panel(
            f"[bold red]Connection failed:[/bold red] {exc}",
            title="[bold red]  Connection Error[/bold red]",
            border_style="red", padding=(1, 2),
        ))
    else:
        logger.exception("Unexpected error: %s", exc)
        console.print(Panel(
            f"[bold red]{type(exc).__name__}:[/bold red] {exc}",
            title="[bold red]  Unexpected Error[/bold red]",
            border_style="red", padding=(1, 2),
        ))
    raise typer.Exit(code=1)


def _execute_order(validated: dict) -> None:
    """Place an order with a live spinner and display the result panel.

    Calls :func:`place_order` inside a :class:`rich.progress.Progress`
    spinner context so the terminal shows activity while the HTTP request
    is in flight.  On success a green result panel is printed.  On any
    exception, :func:`_handle_order_errors` is called (which exits).

    Args:
        validated: Clean parameter dict returned by :func:`validate_all`.
                   Expected keys: ``symbol``, ``side``, ``order_type``,
                   ``quantity``, ``price``.
    """
    result = None

    with Progress(
        SpinnerColumn(),
        TextColumn("[bold cyan]{task.description}[/bold cyan]"),
        transient=True,
        console=console,
    ) as progress:
        progress.add_task("Placing order on Binance Testnet…", total=None)
        try:
            result = place_order(
                symbol=validated["symbol"],
                side=validated["side"],
                order_type=validated["order_type"],
                quantity=validated["quantity"],
                price=validated["price"],
            )
        except Exception as exc:
            _handle_order_errors(exc)

    console.print(Panel(
        _result_table(result),
        title="[bold green]  Order Placed Successfully[/bold green]",
        border_style="green", padding=(1, 2),
    ))
    logger.info(
        "Order completed successfully | orderId=%s | status=%s",
        result.get("orderId"), result.get("status"),
    )
    console.print()


# ── place command ──────────────────────────────────────────────────────────────

@app.command(name="place")
def place(
    symbol: str = typer.Option(
        ..., "--symbol",
        help="Trading pair symbol, e.g. [cyan]BTCUSDT[/cyan], [cyan]ETHUSDT[/cyan].",
        show_default=False,
    ),
    side: str = typer.Option(
        ..., "--side",
        help="Order side: [green]BUY[/green] or [red]SELL[/red].",
        show_default=False,
    ),
    order_type: str = typer.Option(
        ..., "--type",
        help="Order type: [yellow]MARKET[/yellow] or [yellow]LIMIT[/yellow].",
        show_default=False,
    ),
    quantity: float = typer.Option(
        ..., "--quantity",
        help="Order quantity as a positive float (e.g. [bold]0.001[/bold]).",
        show_default=False,
    ),
    price: Optional[float] = typer.Option(
        None, "--price",
        help="Limit price — required for LIMIT orders (e.g. [bold]42000[/bold]).",
    ),
    dry_run: bool = typer.Option(
        False, "--dry-run",
        help="Validate inputs and preview the order WITHOUT sending it to the API.",
        is_flag=True,
    ),
) -> None:
    """Place a MARKET or LIMIT order on Binance Futures Testnet.

    Validates all inputs before sending the request.  Use ``--dry-run`` to
    preview the order without actually submitting it to the API.

    Args:
        symbol:     Trading pair symbol (e.g. BTCUSDT, ETHUSDT).
        side:       Order side — BUY or SELL.
        order_type: Order type — MARKET or LIMIT.
        quantity:   Positive float representing the order quantity.
        price:      Limit price; required when --type is LIMIT.
        dry_run:    If True, validate and display but do not call the API.

    \b
    Examples:
      python cli.py place --symbol BTCUSDT --side BUY  --type MARKET --quantity 0.001
      python cli.py place --symbol BTCUSDT --side BUY  --type LIMIT  --quantity 0.001 --price 42000
      python cli.py place --symbol ETHUSDT --side SELL --type MARKET --quantity 0.01
      python cli.py place --symbol BTCUSDT --side BUY  --type LIMIT  --quantity 0.001 --price 42000 --dry-run
    """
    logger.info(
        "CLI [place] invoked | symbol=%s | side=%s | type=%s | qty=%s | price=%s | dry_run=%s",
        symbol, side, order_type, quantity, price, dry_run,
    )

    # 1. Print request summary
    console.print()
    console.print(Panel(
        _summary_table(symbol, side, order_type, quantity, price),
        title="[bold]  Order Request Summary[/bold]",
        border_style="cyan", padding=(1, 2),
    ))

    # 2. Validate
    try:
        validated = validate_all(symbol, side, order_type, quantity, price)
    except ValueError as exc:
        logger.error("Validation failed: %s", exc)
        console.print(Panel(
            f"[bold red]{exc}[/bold red]",
            title="[bold red]  Validation Error[/bold red]",
            border_style="red", padding=(1, 2),
        ))
        raise typer.Exit(code=1)

    # 3. Dry-run early exit
    if dry_run:
        logger.info("Dry-run mode — order NOT submitted.")
        console.print(Panel(
            "[bold yellow]DRY RUN — no order was placed.[/bold yellow]\n\n"
            "[dim]All inputs are valid. Remove [bold]--dry-run[/bold] to submit the order.[/dim]",
            title="[bold yellow]  Dry Run Complete[/bold yellow]",
            border_style="yellow", padding=(1, 2),
        ))
        raise typer.Exit(code=0)

    # 4. Execute order with spinner
    _execute_order(validated)


# ── interactive command ────────────────────────────────────────────────────────

@app.command(name="interactive")
def interactive() -> None:
    """Launch an interactive, prompt-guided order placement flow.

    \b
    Example:
      python cli.py interactive
    """
    # ── Welcome banner ─────────────────────────────────────────────────────────
    console.print()
    console.print(Panel(
        "[bold cyan]  Binance Futures Testnet Trading Bot  [/bold cyan]\n"
        "[dim]  Interactive Order Placement             [/dim]",
        border_style="cyan",
        padding=(1, 4),
        expand=False,
    ))
    console.print()

    logger.info("Interactive mode started.")

    # ── Gather inputs ──────────────────────────────────────────────────────────
    symbol = Prompt.ask(
        "[bold]Symbol[/bold]",
        default="BTCUSDT",
        console=console,
    ).strip().upper()

    side = Prompt.ask(
        "[bold]Side[/bold]",
        choices=["BUY", "SELL"],
        default="BUY",
        console=console,
    ).strip().upper()

    order_type = Prompt.ask(
        "[bold]Order Type[/bold]",
        choices=["MARKET", "LIMIT"],
        default="MARKET",
        console=console,
    ).strip().upper()

    quantity_raw = Prompt.ask(
        "[bold]Quantity[/bold]",
        default="0.001",
        console=console,
    )
    try:
        quantity = float(quantity_raw)
    except ValueError:
        console.print("[bold red]Invalid quantity — must be a number.[/bold red]")
        raise typer.Exit(code=1)

    price: Optional[float] = None
    if order_type == "LIMIT":
        price_raw = Prompt.ask(
            "[bold]Limit Price[/bold]",
            console=console,
        )
        try:
            price = float(price_raw)
        except ValueError:
            console.print("[bold red]Invalid price — must be a number.[/bold red]")
            raise typer.Exit(code=1)

    # ── Validate ───────────────────────────────────────────────────────────────
    try:
        validated = validate_all(symbol, side, order_type, quantity, price)
    except ValueError as exc:
        logger.error("Validation failed in interactive mode: %s", exc)
        console.print(Panel(
            f"[bold red]{exc}[/bold red]",
            title="[bold red]  Validation Error[/bold red]",
            border_style="red", padding=(1, 2),
        ))
        raise typer.Exit(code=1)

    # ── Confirmation ───────────────────────────────────────────────────────────
    console.print()
    console.print(Panel(
        _summary_table(
            validated["symbol"],
            validated["side"],
            validated["order_type"],
            validated["quantity"],
            validated["price"],
        ),
        title="[bold]  Confirm Your Order[/bold]",
        border_style="cyan", padding=(1, 2),
    ))

    if not Confirm.ask("[bold]Proceed and place this order?[/bold]", default=False, console=console):
        logger.info("Interactive order cancelled by user.")
        console.print("[dim]Order cancelled — no request was sent.[/dim]\n")
        raise typer.Exit(code=0)

    # ── Execute with spinner ───────────────────────────────────────────────────
    console.print()
    _execute_order(validated)


# ── Entry point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app()
