import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { validReference, displayPhotoSource } from '../catalog-photos.js';

const json = JSON.parse(readFileSync(new URL('../catalog-photos.json',import.meta.url),'utf8'));
const inventory = JSON.parse(readFileSync(new URL('../../photo-dataset-sources.json',import.meta.url),'utf8'));
const catalog = readFileSync(new URL('../../backend/app/catalog.py',import.meta.url),'utf8');
const ids = Array.from(catalog.matchAll(/^\s*'([a-z_]+)':product\(/gm),m=>m[1]);

test('Every catalog type maps to one distinct, credited photo source',()=>{
  assert.equal(ids.length,10);
  assert.deepEqual(json.entries.map(r=>r.product_type).sort(),ids.sort());
  assert.equal(inventory.primary_dataset.source_records,json.entries.length);
  assert.equal(new Set(json.entries.map(r=>r.source_url)).size,ids.length);
  for(const entry of json.entries){
    assert.ok(validReference(entry),entry.file);
    assert.ok(entry.credit.trim());
    assert.ok(entry.date);
    assert.equal(new URL(entry.source_url).hostname,'commons.wikimedia.org');
  }
});

test('Invalid destinations, incomplete credits and license mismatches are rejected',()=>{
  const sample=json.entries[0];
  for(const update of [
    {source_url:'https://example.org/other.jpg'}, {license_url:'https://example.org/licenses/'},
    {source_url:'javascript:alert(1)'}, {license:'CC BY-SA 4.0'}, {credit:''}, {file:'../redirect.jpg'}
  ])assert.equal(validReference({...sample,...update}),false);
});

test('Form shows local metadata with optional external links and sends no order data',async t=>{
  const requests=[];
  t.mock.method(globalThis,'fetch',async(url,settings)=>{
    requests.push({url,settings});
    return {ok:true,json:async()=>json};
  });
  const tags=[];
  globalThis.document={createElement(tag){
    tags.push(tag);
    return {tag,children:[],append(...nodes){this.children.push(...nodes);}};
  }};
  t.after(()=>{delete globalThis.document;});
  const notes=[];
  const heading={parentNode:{},after(note){notes.push(note);}};
  await displayPhotoSource(heading,'chair');
  await displayPhotoSource(heading,'kitchen_cabinet');
  await displayPhotoSource(heading,'unlisted');
  await displayPhotoSource({parentNode:null},'bed');
  assert.equal(notes.length,2);
  assert.equal(requests.length,1);
  assert.equal(requests[0].url.href,new URL('../catalog-photos.json',import.meta.url).href);
  assert.equal(requests[0].settings.mode,'same-origin');
  assert.equal(requests[0].settings.redirect,'error');
  assert.deepEqual(new Set(tags),new Set(['details','summary','p','a','small']));
  assert.match(notes[0].children[0].textContent,/chair/i);
  assert.match(notes[1].children[0].textContent,/wall cabinet/i);
  for(const note of notes){
    const links=note.children[1].children.filter(child=>child.tag==='a');
    assert.equal(links.length,2);
    for(const link of links){
      assert.equal(link.rel,'noopener noreferrer');
      assert.equal(link.referrerPolicy,'no-referrer');
      assert.equal(link.target,'_blank');
    }
  }
});
