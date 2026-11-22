import { copyFileSync } from 'node:fs';

const source = new URL('../node_modules/swagger-ui-dist/', import.meta.url);
const destination = new URL('../dist/assets/', import.meta.url);
for (const file of [
  'swagger-ui.css', 'swagger-ui-bundle.js', 'swagger-ui-bundle.js.LICENSE.txt', 'favicon-32x32.png',
]) {
  copyFileSync(new URL(file, source), new URL(file, destination));
}
copyFileSync(new URL('LICENSE', source), new URL('swagger-ui-LICENSE.txt', destination));
copyFileSync(new URL('NOTICE', source), new URL('swagger-ui-NOTICE.txt', destination));
