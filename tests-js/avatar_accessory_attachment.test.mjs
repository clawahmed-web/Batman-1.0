import test from "node:test";
import assert from "node:assert/strict";
import { validateBatmanAccessoryDescriptor, attachBatmanAccessory } from "../app/dashboard/static/avatar_accessory_attachment.js";

const hash = "a".repeat(64);
const catalogRecord = { profile_id:"jarvis", sha256:"b".repeat(64), compatible_model_sha256:hash, attachment_status:"catalogued_not_attached" };
const descriptor = {
  profileId: "jarvis", compatibleModelSha256: hash, assetSha256: "b".repeat(64),
  anchorBone: "head", position: {x:0,y:0,z:0}, rotation: {x:0,y:0,z:0},
  scale: {x:1,y:1,z:1}
};

test("accepts explicit profile and exact model hash mapping", () => {
  assert.equal(validateBatmanAccessoryDescriptor(descriptor, "jarvis", hash).anchorBone, "head");
});
test("rejects cross-profile and model-hash mismatch", () => {
  assert.throws(() => validateBatmanAccessoryDescriptor(descriptor, "edith", hash), /different assistant/);
  assert.throws(() => validateBatmanAccessoryDescriptor(descriptor, "jarvis", "c".repeat(64)), /exact VRM/);
});
test("rejects unknown anchors and out-of-range transforms", () => {
  assert.throws(() => validateBatmanAccessoryDescriptor({...descriptor, anchorBone:"unknown"}, "jarvis", hash), /anchor/);
  assert.throws(() => validateBatmanAccessoryDescriptor({...descriptor, scale:{x:99,y:1,z:1}}, "jarvis", hash), /range/);
});
test("attaches rigid cloned meshes and detaches idempotently", () => {
  const disposed = { geometry:0, material:0, texture:0 };
  const texture = { isTexture:true, clone(){return {isTexture:true, needsUpdate:false, dispose(){disposed.texture++;}}} };
  const geometry = { clone(){return {dispose(){disposed.geometry++;}}} };
  const material = { map:texture, clone(){return { map:this.map, dispose(){disposed.material++;} };} };
  const sourceNode = { isMesh:true, geometry, material, children:[], traverse(fn){fn(this);}, clone(){
    return { isMesh:false, userData:{}, position:{set(){}}, rotation:{set(){}}, scale:{set(){}},
      parent:null, children:[], traverse(fn){fn(this); fn(this.children[0]);},
      children:[{isMesh:true, geometry, material, children:[]}] };
  }};
  const anchor = { add(node){node.parent=this;}, remove(node){node.parent=null;} };
  const vrm = { scene:{}, humanoid:{getNormalizedBoneNode(){return anchor;}} };
  const result = attachBatmanAccessory({vrm, accessoryGltf:{scene:sourceNode}, descriptor, catalogRecord, profileId:"jarvis", modelSha256:hash});
  assert.equal(result.object.parent, anchor);
  assert.equal(result.detach(), true);
  assert.equal(result.detach(), false);
  assert.equal(disposed.geometry, 1);
  assert.equal(disposed.material, 1);
  assert.equal(disposed.texture, 1);
  assert.notEqual(result.object.children[0].material.map, texture);
});

test("clones accessory textures so source GLTF resources can be disposed safely", () => {
  let textureDisposals = 0;
  const sourceTexture = {
    isTexture:true,
    clone(){ return {isTexture:true, needsUpdate:false, dispose(){textureDisposals++;}}; }
  };
  const sourceMaterial = {
    map:sourceTexture,
    clone(){ return {map:this.map, dispose(){}}; }
  };
  const geometry = {clone(){return {dispose(){}}}};
  const mesh = {isMesh:true, geometry, material:sourceMaterial, children:[], traverse(fn){fn(this);}};
  const root = {userData:{}, position:{set(){}}, rotation:{set(){}}, scale:{set(){}},
    parent:null, children:[mesh], traverse(fn){fn(this); fn(mesh);},
    clone(){ return {userData:{}, position:{set(){}}, rotation:{set(){}}, scale:{set(){}},
      parent:null, children:[{isMesh:true, geometry, material:sourceMaterial}],
      traverse(fn){fn(this); fn(this.children[0]);}}; }};
  const anchor = {add(node){node.parent=this;}, remove(node){node.parent=null;}};
  const vrm = {scene:{}, humanoid:{getNormalizedBoneNode(){return anchor;}}};
  const result = attachBatmanAccessory({vrm, accessoryGltf:{scene:root}, descriptor, catalogRecord, profileId:"jarvis", modelSha256:hash});
  const attachedTexture = result.object.children[0].material.map;
  assert.notEqual(attachedTexture, sourceTexture);
  assert.equal(attachedTexture.needsUpdate, true);
  result.detach();
  assert.equal(textureDisposals, 1);
});

test("rejects skinned meshes rather than guessing a rig remap", () => {
  const bad = {scene:{traverse(fn){fn({isSkinnedMesh:true});}}};
  const anchor = {add(){}};
  const vrm = {scene:{}, humanoid:{getNormalizedBoneNode(){return anchor;}}};
  assert.throws(() => attachBatmanAccessory({vrm, accessoryGltf:bad, descriptor, catalogRecord, profileId:"jarvis", modelSha256:hash}), /rigid mesh/);
});

test("rejects catalog records from another asset or profile", () => {
  const anchor = {add(){}};
  const vrm = {scene:{}, humanoid:{getNormalizedBoneNode(){return anchor;}}};
  assert.throws(() => attachBatmanAccessory({
    vrm, accessoryGltf:{scene:{traverse(){}, clone(){return {position:{set(){}},rotation:{set(){}},scale:{set(){}},userData:{},traverse(){}};}}},
    descriptor, catalogRecord:{...catalogRecord, sha256:"c".repeat(64)}, profileId:"jarvis", modelSha256:hash
  }), /catalog record/);
});
