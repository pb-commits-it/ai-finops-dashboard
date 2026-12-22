import { createHash } from 'node:crypto';
import {
  cpSync,
  existsSync,
  mkdirSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from 'node:fs';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { fieldFaviconSVG } from '@field-kit/design';

const rootDir = fileURLToPath(new URL('../..', import.meta.url));
const publicDir = resolve(rootDir, 'web/public');

function sha256Bytes(buf) {
  return createHash('sha256').update(buf).digest('hex');
}

function verifyLedgerReceipt(ledgerRel, receiptRel) {
  const lAbs = resolve(rootDir, ledgerRel);
  const rAbs = resolve(rootDir, receiptRel);
  if (!existsSync(lAbs) || !existsSync(rAbs)) {
    throw new Error(`Missing ${ledgerRel} or ${receiptRel}`);
  }
  const lBytes = readFileSync(lAbs);
  const receipt = JSON.parse(readFileSync(rAbs, 'utf8'));
  if (receipt.ledger_bytes !== lBytes.byteLength) {
    throw new Error(`Byte-length mismatch on ${ledgerRel}`);
  }
  if (receipt.ledger_sha256 !== sha256Bytes(lBytes)) {
    throw new Error(`SHA-256 mismatch on ${ledgerRel}`);
  }
  return JSON.parse(lBytes.toString('utf8'));
}

function stage() {
  const recDoc = verifyLedgerReceipt(
    'projections/srh-run2.finops.v1.json',
    'projections/srh-run2.receipt.v1.json',
  );
  verifyLedgerReceipt(
    'samples/finops-sample-v1/finops.ledger.v1.json',
    'samples/finops-sample-v1/finops.receipt.v1.json',
  );

  rmSync(publicDir, { recursive: true, force: true });
  mkdirSync(publicDir, { recursive: true });
  writeFileSync(
    resolve(publicDir, 'favicon.svg'),
    `${fieldFaviconSVG()}\n`,
    'utf8',
  );

  for (const dirName of ['projections', 'tariffs', 'sources', 'samples']) {
    cpSync(resolve(rootDir, dirName), resolve(publicDir, dirName), {
      recursive: true,
    });
  }

  // Emit compact browser view projection (same verified aggregates/buckets/categories/featured tickets,
  // omitting the 900-row raw tickets_ledger array so Slow-4G mobile hydration stays ~28 KB).
  const viewDoc = {
    ...recDoc,
    models: recDoc.models.map((m) => {
      const copy = { ...m };
      delete copy.tickets_ledger;
      return copy;
    }),
  };
  writeFileSync(
    resolve(publicDir, 'projections/srh-run2.view.v1.json'),
    `${JSON.stringify(viewDoc, null, 2)}\n`,
    'utf8',
  );
}

stage();
