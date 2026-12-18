import axios from 'axios';

// Synthetic example hosts only.
export const BASE_URL = __DEV__ ? 'https://uat-api.shoplite.example' : 'https://api.shoplite.example';
// const OLD_URL = 'https://old-api.shoplite.example';
export const api = axios.create({ baseURL: BASE_URL });

export const getOrders = () => api.get('/api/orders');
export const getOrder = (id: number) => api.get(`/api/orders/${id}`);
export const login = (body: object) => api.post("/api/auth/login", body);
