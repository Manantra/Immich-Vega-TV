// SPDX-License-Identifier: GPL-3.0-only
// Test-only synthetic JSON. The body is not an actual image.
const prefix='{"error":"none","status":200,"mime":"image/png","body":"';
const suffix='"}';
const count=4196080;
const pattern='QUJD';
export function makeSyntheticEnvelope():string{
  return prefix+pattern.repeat(count/4)+suffix;
}
export function checkSyntheticEnvelope(value:unknown):value is string{
  if(typeof value!=='string'||value.length!==prefix.length+count+suffix.length||
    !value.startsWith(prefix)||!value.endsWith(suffix))return false;
  for(let i=0;i<count;i++)if(value.charCodeAt(prefix.length+i)!==pattern.charCodeAt(i%4))return false;
  return true;
}
