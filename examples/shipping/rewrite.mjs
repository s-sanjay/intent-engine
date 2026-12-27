import { createInterface } from "node:readline";

const broken = process.argv.includes("--broken");

function shipsFree(subtotal) {
  return broken ? subtotal > 50 : subtotal >= 50;
}

for await (const line of createInterface({ input: process.stdin })) {
  const { subtotal } = JSON.parse(line);
  console.log(JSON.stringify({ output: shipsFree(subtotal) }));
}
