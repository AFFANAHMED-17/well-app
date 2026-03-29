import axios from 'axios';

const api = axios.create({
  baseURL: 'http://localhost:8000/api'
});

export const getStats = async () => {
    const res = await api.get('/stats');
    return res.data;
};

export const getHistory = async () => {
    const res = await api.get('/history');
    return res.data;
};

export const getPrediction = async (id) => {
    const res = await api.get(`/history/${id}`);
    return res.data;
};

export const deletePrediction = async (id) => {
    const res = await api.delete(`/history/${id}`);
    return res.data;
};

export const generateReport = async (title, pred_ids) => {
    const res = await api.post('/report', { title, pred_ids });
    return res.data;
};

export const fetchLocationInfo = async (lat, lon) => {
    const res = await api.get(`/location-info?lat=${lat}&lon=${lon}`);
    return res.data;
};

export const runPrediction = async (data) => {
    const res = await api.post('/predict', data);
    return res.data;
};

export const getReports = async () => {
    const res = await api.get('/reports');
    return res.data;
};

export const downloadReport = async (id) => {
    const res = await api.get(`/report/${id}/download`, { responseType: 'blob' });
    return res.data;
};

export default api;
