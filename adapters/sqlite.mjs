// This rewrite uses arithmetic on the whole field. Pass --broken to rehearse a regression.
import { createInterface } from 'node:readline';
const broken = process.argv.includes('--broken');
for await (const line of createInterface({ input: process.stdin })) {
  const { hi, lo } = JSON.parse(line);
  const field = (hi << 8) | lo;
  const valid = field >= 512 && !(field & (field - 1));
  const output = field === 1 ? (broken ? 1 : 65536) : valid ? field : 0;
  console.log(JSON.stringify({output}));
}
