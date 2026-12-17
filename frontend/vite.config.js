import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { readFileSync } from 'node:fs';

// Only the supplier's browser Agent configuration belongs in this bundle.
// Backend token.api.key configuration must NEVER be used here.
function gssoConfig() {
  return {
    name: 'gsso-browser-config',
    resolveId(id) { if (id === 'virtual:gsso-config') return '\0gsso-config'; },
    load(id) {
      if (id !== '\0gsso-config') return;
      const xml = process.env.AX_GSSO_CONFIG ? readFileSync(process.env.AX_GSSO_CONFIG, 'utf8') : '';
      if (xml && (!xml.includes('<X509Certificate>') || !xml.includes('/agentservice/unity/negotiate.do') || /PRIVATE KEY|token\.api\.key|\/agentservice\/token\//i.test(xml))) {
        throw new Error('AX_GSSO_CONFIG must be the supplier-issued React Agent configuration, not a backend API configuration');
      }
      return `export default ${JSON.stringify(xml)};`;
    },
  };
}
export default defineConfig({ plugins: [react(), gssoConfig()], server: { port: 5173, strictPort: true, proxy: { '/api': 'http://127.0.0.1:8000' } } });
