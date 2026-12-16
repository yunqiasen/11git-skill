import { fileURLToPath, pathToFileURL } from 'node:url';
import path from 'node:path';

export async function resolve(specifier, context, nextResolve) {
  if (specifier === '@jackwener/opencli/browser/page') {
    return { url: pathToFileURL(path.join(path.dirname(fileURLToPath(import.meta.url)), 'page-fixture.mjs')).href, shortCircuit: true };
  }
  return nextResolve(specifier, context);
}
