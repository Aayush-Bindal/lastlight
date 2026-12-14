// Run the offline reviewer with simulated clicks, including skips and edits.
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import { runInNewContext } from 'node:vm';
import { randomUUID } from 'node:crypto';

const dir = new URL('../../local-data/camera-study/', import.meta.url);
const codes = new Set();
for (let pack=1; pack<=5; pack++) {
  const html=readFileSync(new URL('review-'+pack+'.html',dir),'utf8');
  assert.doesNotMatch(html,/https?:|forecast|probability|\.joblib|fetch\(/);
  const element=()=>({
    children:[], replaceChildren(){this.children=[]},
    append(item){this.children.push(item)},contains(item){return this.children.includes(item)}
  });
  const els={count:element(),frames:element(),actions:element(),note:element()};
  let output;
  const env={
    crypto:{randomUUID},Blob,URL,setTimeout:fn=>fn(),
    Image: class {
      set src(path){assert.ok(existsSync(new URL(path,dir)));this.onload()}
    },
    document:{getElementById:k=>els[k],createElement:type=>type==='a'?{
      click(){output=fetch(this.href).then(r=>r.json())}
    }:element()}
  };
  runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],env,{timeout:2000});
  const count=Number(els.count.textContent.split('/')[1]);
  assert.ok(count>1);
  const click=i=>{const b=els.actions.children.at(i);assert.ok(!b.disabled);b.onclick()};
  click(1);click(-1);
  for(let i=0;i<count;i++){
    assert.equal(els.frames.children.length,3);
    click(i===0?5:3);
  }
  assert.equal(els.count.textContent,'Complete');
  click(0);
  const {answers}=await output;
  assert.equal(answers.length,count);
  assert.equal(answers[0].rating,null);
  for (const [i,item] of answers.entries()){
    if(i)assert.equal(item.rating,4);
    assert.ok(!codes.has(item.code));codes.add(item.code);
  }
}
console.log('Offline review checks passed for',codes.size,'unique evening sequences');
