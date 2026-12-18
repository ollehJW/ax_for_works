import { defineConfig, loadEnv } from 'vite';
import react from '@vitejs/plugin-react';
import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const frontendDir = dirname(fileURLToPath(import.meta.url));

// Only the supplier's browser Agent configuration belongs in this bundle.
// Backend token.api.key configuration must NEVER be used here.
function gssoConfig(configPath) {
  return {
    name: 'gsso-browser-config',
    resolveId(id) { if (id === 'virtual:gsso-config') return '\0gsso-config'; },
    load(id) {
      if (id !== '\0gsso-config') return;
      const xml = configPath ? readFileSync(resolve(frontendDir, configPath), 'utf8') : '';
      if (xml && (!xml.includes('<X509Certificate>') || !xml.includes('/agentservice/unity/negotiate.do') || /PRIVATE KEY|token\.api\.key|\/agentservice\/token\//i.test(xml))) {
        throw new Error('AX_GSSO_CONFIG must be the supplier-issued React Agent configuration, not a backend API configuration');
      }
      return `export default ${JSON.stringify(xml)};`;
    },
  };
}
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, frontendDir, 'AX_');
  const configPath = process.env.AX_GSSO_CONFIG ?? env.AX_GSSO_CONFIG;
  return { plugins: [react(), gssoConfig(configPath)], server: { port: 5173, strictPort: true, proxy: { '/api': 'http://127.0.0.1:8000' } } };
});
