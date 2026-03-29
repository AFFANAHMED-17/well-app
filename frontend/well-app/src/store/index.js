// src/store/index.js
import { create } from 'zustand';

export const useStore = create((set, get) => ({
  // Toast notifications
  toasts: [],
  addToast: (msg, type='info') => {
    const id = Date.now();
    set(s => ({ toasts: [...s.toasts, { id, msg, type }] }));
    setTimeout(() => set(s => ({ toasts: s.toasts.filter(t => t.id !== id) })), 3500);
  },

  // Prediction form state
  formData: {
    latitude: 22.7, longitude: 78.5,
    location_name: '',
    swl: 15, rainfall: 1200, elevation: 400, slope: 5,
    ec: 700, chloride: 100, fluoride: 1.0, nitrate: 30, iron: 0.3,
    aquifer_material: 3, lithology_code: 1, soil_code: 4, well_type: 1,
    depth_of_bedrock: 6, draw_down: 5, transmissivity: 439,
    storage_coefficient: 0.001, temporal_water_level: 12,
    year_of_drill: 2024, depth_of_drill: 150, notes: ''
  },
  setFormData: (updates) => set(s => ({ formData: { ...s.formData, ...updates } })),

  // Last prediction result
  lastResult: null,
  setLastResult: (r) => set({ lastResult: r }),

  // History
  history: [],
  historyTotal: 0,
  setHistory: (items, total) => set({ history: items, historyTotal: total }),

  // Stats
  stats: null,
  setStats: (s) => set({ stats: s }),

  // Selected for report
  selectedIds: new Set(),
  toggleSelected: (id) => set(s => {
    const next = new Set(s.selectedIds);
    next.has(id) ? next.delete(id) : next.add(id);
    return { selectedIds: next };
  }),
  clearSelected: () => set({ selectedIds: new Set() }),

  // Realtime location data
  locationData: null,
  setLocationData: (d) => set({ locationData: d }),
  locationLoading: false,
  setLocationLoading: (v) => set({ locationLoading: v }),
}));