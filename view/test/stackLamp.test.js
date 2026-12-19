import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { stackLampOperation } from "../src/utils/standLamp.js";

const deploy = { event_type: "terraform.finished", action: "deploy", status: "succeeded" };

test("a stack's lamp reads only a deploy or destroy, so a diff or generate never paints it", () => {
  const diff = { event_type: "terraform.diff", action: "diff", status: "running" };
  const generate = { event_type: "terraform.generate", action: "generate", status: "running" };
  assert.equal(stackLampOperation(diff), null);
  assert.equal(stackLampOperation(generate), null);
});

test("the stack lamp in format.js reads only that operation", () => {
  const format = readFileSync(new URL("../src/utils/format.js", import.meta.url), "utf8");
  const stackLamp = format.slice(format.indexOf("export function stackLamp("), format.indexOf("const STACK_LAMP_TITLE"));
  assert.match(stackLamp, /last_operation: stackLampOperation\(last\.last_operation\)/);
});

test("a running deploy or destroy still paints a stack", () => {
  const running = { event_type: "terraform.finished", action: "deploy", status: "running" };
  const destroy = { event_type: "terraform.finished", action: "destroy", status: "running" };
  assert.equal(stackLampOperation(running), running);
  assert.equal(stackLampOperation(destroy), destroy);
  assert.equal(stackLampOperation(null), null);
  assert.equal(stackLampOperation(deploy), deploy);
});
