import { defineConfig } from 'vite';

/**
 * Lightweight live Director Bridge plugin for dev mode:
 * POST http://127.0.0.1:5176/__director with JSON payload -> pushes immediately to browser via HMR WebSocket.
 */
function directorBridgePlugin() {
  return {
    name: 'aertas-director-bridge',
    configureServer(server) {
      server.middlewares.use('/__director', (req, res, next) => {
        if (req.method !== 'POST') return next();
        let body = '';
        req.on('data', (chunk) => {
          body += chunk;
        });
        req.on('end', () => {
          try {
            const payload = JSON.parse(body || '{}');
            server.ws.send('director:cmd', payload);
            res.statusCode = 200;
            res.setHeader('Content-Type', 'application/json');
            res.end(JSON.stringify({ ok: true, sent: payload }));
          } catch (err) {
            res.statusCode = 400;
            res.setHeader('Content-Type', 'application/json');
            res.end(JSON.stringify({ ok: false, error: err.message }));
          }
        });
      });
    },
  };
}

export default defineConfig({
  base: './',
  plugins: [directorBridgePlugin()],
  server: {
    host: '0.0.0.0',
    port: 5176,
    strictPort: true,
    hmr: {
      overlay: true,
    },
  },
  build: {
    outDir: '../../../aertas.com/experiments/1946',
    emptyOutDir: true,
    assetsInlineLimit: 0,
  },
});
