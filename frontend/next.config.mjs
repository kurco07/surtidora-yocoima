// Dirección del backend (Django). Next.js hace de proxy de /api/*: para el
// navegador todo es el mismo sitio, así funciona la cookie de sesión sin CORS.
const BACKEND_URL = process.env.BACKEND_URL || 'http://127.0.0.1:8000';

/** @type {import('next').NextConfig} */
const nextConfig = {
  async rewrites() {
    return [{ source: '/api/:path*', destination: `${BACKEND_URL}/api/:path*` }];
  },
};

export default nextConfig;
