import test from "node:test";
import assert from "node:assert/strict";
import {
  batmanAccessoryMappingKey, loadBatmanAccessoryMapping,
  saveBatmanAccessoryMapping, removeBatmanAccessoryMapping
} from "../app/dashboard/static/avatar_accessory_mappings.js";

const model = "a".repeat(64), asset = "b".repeat(64);
const descriptor = {
  profileId:"jarvis", compatibleModelSha256:model, assetSha256:asset, anchorBone:"head",
  position:{x:0.1,y:-0.2,z:0.3}, rotation:{x:0,y:1.2,z:0}, scale:{x:1.1,y:1,z:0.9}
};
class MemoryStorage {
  values = new Map();
  getItem(key) { return this.values.has(key) ? this.values.get(key) : null; }
  setItem(key,value) { this.values.set(key,String(value)); }
  removeItem(key) { this.values.delete(key); }
}

test("mapping key is isolated by profile, exact model and asset hashes", () => {
  const first = batmanAccessoryMappingKey("jarvis",model,asset);
  assert.notEqual(first,batmanAccessoryMappingKey("edith",model,asset));
  assert.notEqual(first,batmanAccessoryMappingKey("jarvis","c".repeat(64),asset));
  assert.notEqual(first,batmanAccessoryMappingKey("jarvis",model,"d".repeat(64)));
  assert.throws(()=>batmanAccessoryMappingKey("../jarvis",model,asset),/valid profile/);
});
test("saves and restores bounded transforms for the exact mapping", () => {
  const storage = new MemoryStorage();
  const saved = saveBatmanAccessoryMapping(storage,descriptor);
  assert.deepEqual(loadBatmanAccessoryMapping(storage,"jarvis",model,asset),saved);
  assert.equal(loadBatmanAccessoryMapping(storage,"edith",model,asset),null);
  assert.equal(loadBatmanAccessoryMapping(storage,"jarvis","c".repeat(64),asset),null);
});
test("rejects transforms outside safe position, rotation and scale bounds", () => {
  const storage = new MemoryStorage();
  assert.throws(()=>saveBatmanAccessoryMapping(storage,{...descriptor,position:{x:3,y:0,z:0}}),/range/);
  assert.throws(()=>saveBatmanAccessoryMapping(storage,{...descriptor,rotation:{x:7,y:0,z:0}}),/range/);
  assert.throws(()=>saveBatmanAccessoryMapping(storage,{...descriptor,scale:{x:0,y:1,z:1}}),/range/);
});
test("removes an individual model-bound mapping", () => {
  const storage = new MemoryStorage();
  saveBatmanAccessoryMapping(storage,descriptor);
  removeBatmanAccessoryMapping(storage,"jarvis",model,asset);
  assert.equal(loadBatmanAccessoryMapping(storage,"jarvis",model,asset),null);
});
test("discards malformed persisted mapping rather than applying it", () => {
  const storage = new MemoryStorage(), key = batmanAccessoryMappingKey("jarvis",model,asset);
  storage.setItem(key,"{broken");
  assert.equal(loadBatmanAccessoryMapping(storage,"jarvis",model,asset),null);
  assert.equal(storage.getItem(key),null);
});
