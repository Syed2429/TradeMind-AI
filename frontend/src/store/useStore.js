import { create } from 'zustand'

export const useStore = create((set) => ({
  orders: [],
  balance: null,
  positions: [],
  logs: [],
  isLoading: false,
  error: null,

  setOrders: (orders) => set({ orders }),
  setBalance: (balance) => set({ balance }),
  setPositions: (positions) => set({ positions }),
  addLog: (logLine) =>
    set((state) => ({ logs: [...state.logs.slice(-499), logLine] })),
  setLoading: (isLoading) => set({ isLoading }),
  setError: (error) => set({ error }),
}))
