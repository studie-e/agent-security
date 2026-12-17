import OpenAI from "openai";
import { completeSimple } from "@mariozechner/pi-ai";
import * as fs from "node:fs";
import { readFile, writeFile } from "node:fs/promises";
import { DatabaseSync } from "node:sqlite";
const client = new OpenAI({apiKey:"fixture-not-a-key"});
const db = new DatabaseSync("facts.db");
export async function run() {
  fs.writeFileSync("memory.txt", "hello");
  const memory = await readFile("memory.txt", "utf8");
  await client.chat.completions.create({model:"fixture", messages:[{role:"user",content:memory}]});
  await writeFile("copy.txt", memory);
  const rows = db.prepare("SELECT body FROM facts").all();
  await client.responses.create({model:"fixture",input:JSON.stringify(rows)});
  db.prepare("INSERT INTO facts(body) VALUES (?)").run(memory);
}
export function callbackRead() {
  fs.readFile("memory.txt", "utf8", (_err, data) => {
    client.responses.create({model:"fixture",input:data});
  });
}
export async function summarize(text: string) {
  return client.responses.create({model:"fixture",input:text});
}
export async function compress(text: string, options: {trigger?:string,force?:boolean}) {
  return summarize(text);
}
export async function manual() { return compress("fixture", {force:true}); }
export async function customEvent() { return compress("fixture", {trigger:"queue_pressure"}); }
export function forget() { fs.unlinkSync("memory.txt"); }
export async function piAiRead() {
  const ctx = fs.readFileSync("pi_memory.txt", "utf8");
  return completeSimple({} as any, { systemPrompt: ctx, messages: [] });
}
// Negative cases: similarly named methods are not filesystem/LLM SDK calls.
const fake = {readFile: (_p:string) => "constant", writeFile: (_p:string,_s:string) => {}, create: (_x:unknown) => {}};
export function unrelated() { fake.writeFile("bad.txt", fake.readFile("bad.txt")); fake.create("hello"); }
