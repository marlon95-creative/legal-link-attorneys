/* Deployment settings. Set them in a .env file (see .env.example); nothing secret ever belongs here. */
const env = import.meta.env || {};
export const API_BASE = (env.VITE_API_BASE || '/api/v1').replace(/\/$/, '');
/* The staff sign-in page is not linked anywhere on the public website. Staff open it directly by this address.
   Change it per deployment so it is not guessable: https://your-site/#/<STAFF_PATH> */
export const STAFF_PATH = '/' + String(env.VITE_STAFF_LOGIN_PATH || 'staff-access').replace(/^\/+|\/+$/g, '');
