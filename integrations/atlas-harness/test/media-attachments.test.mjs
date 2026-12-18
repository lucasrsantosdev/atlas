import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, mkdir, readFile, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { persistUploadedFiles } from '../src/media-tools.mjs';
import { createCodingTools } from '../src/coding-tools.mjs';

function makePdf(text) {
  const stream = 'BT /F1 18 Tf 20 100 Td (' + text + ') Tj ET';
  const objects = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 144] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
    '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
    '<< /Length ' + Buffer.byteLength(stream) + ' >> stream\n' + stream + '\nendstream',
  ];
  let pdf = '%PDF-1.4\n';
  const offsets = [0];
  for (let i = 0; i < objects.length; i += 1) {
    offsets.push(Buffer.byteLength(pdf));
    pdf += (i + 1) + ' 0 obj\n' + objects[i] + '\nendobj\n';
  }
  const xrefOffset = Buffer.byteLength(pdf);
  pdf += 'xref\n0 ' + (objects.length + 1) + '\n0000000000 65535 f \n';
  for (const offset of offsets.slice(1)) pdf += String(offset).padStart(10, '0') + ' 00000 n \n';
  pdf += 'trailer\n<< /Size ' + (objects.length + 1) + ' /Root 1 0 R >>\nstartxref\n' + xrefOffset + '\n%%EOF';
  return Buffer.from(pdf, 'binary');
}

test('persists arbitrary uploaded files safely inside the workspace', async () => {
  const workspace = await mkdtemp(join(tmpdir(), 'atlas-upload-'));
  try {
    const refs = await persistUploadedFiles([{
      name: '..\\private\\notes.txt', mediaType: 'text/plain', data: Buffer.from('private notes').toString('base64'),
    }], { workspace, sessionId: 'session-test' });
    assert.equal(refs.length, 1);
    assert.equal(refs[0].type, 'atlas_file_ref');
    assert.equal(refs[0].name, 'notes.txt');
    assert.match(refs[0].path, /^\.agent-harness\/uploads\/session-test\//);
    assert.equal(await readFile(join(workspace, refs[0].path), 'utf8'), 'private notes');
  } finally { await rm(workspace, { recursive: true, force: true }); }
});

test('rejects malformed uploaded file data', async () => {
  const workspace = await mkdtemp(join(tmpdir(), 'atlas-upload-invalid-'));
  try {
    await assert.rejects(persistUploadedFiles([{ name: 'bad.txt', mediaType: 'text/plain', data: 'not base64!' }], {
      workspace, sessionId: 'session-test',
    }), /invalid Base64/i);
  } finally { await rm(workspace, { recursive: true, force: true }); }
});

test('read_file extracts page-separated text from an uploaded PDF', async () => {
  const workspace = await mkdtemp(join(tmpdir(), 'atlas-pdf-'));
  try {
    await mkdir(workspace, { recursive: true });
    await writeFile(join(workspace, 'sample.pdf'), makePdf('Hello Atlas PDF'));
    const registry = createCodingTools({ workspace, allowShell: false });
    const result = await registry.execute('read_file', { path: 'sample.pdf' }, {});
    assert.match(result.content, /Page 1/);
    assert.match(result.content, /Hello Atlas PDF/);
  } finally { await rm(workspace, { recursive: true, force: true }); }
});

test('extracts selectable PDF text during upload so Chat mode can read it too', async () => {
  const workspace = await mkdtemp(join(tmpdir(), 'atlas-pdf-upload-'));
  try {
    const pdf = makePdf('Chat mode can inspect this PDF');
    const refs = await persistUploadedFiles([{
      name: 'brief.pdf', mediaType: 'application/pdf', data: pdf.toString('base64'),
    }], { workspace, sessionId: 'session-test' });
    assert.match(refs[0].extracted_text, /Chat mode can inspect this PDF/);
    assert.match(refs[0].path, /\.agent-harness\/uploads/);
  } finally { await rm(workspace, { recursive: true, force: true }); }
});
