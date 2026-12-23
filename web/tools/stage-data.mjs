import { mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { fieldFaviconSVG } from '@field-kit/design';

const rootDir = fileURLToPath(new URL('../..', import.meta.url));
const publicDir = resolve(rootDir, 'web/public');

rmSync(publicDir, { recursive: true, force: true });
mkdirSync(publicDir, { recursive: true });
writeFileSync(resolve(publicDir, 'favicon.svg'), `${fieldFaviconSVG()}\n`, 'utf8');
