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

// Separate parsing and URI construction controls. Validation is performed
// against the full synthetic pattern, not just length or the MIME label.
export function checkSyntheticBody(value:unknown):value is string{
  if(typeof value!=='string'||value.length!==count)return false;
  for(let i=0;i<count;i++)if(value.charCodeAt(i)!==pattern.charCodeAt(i%4))return false;
  return true;
}
export function parseSyntheticBody(raw:string):string{
  const result=JSON.parse(raw);
  if(!result||result.error!=='none'||result.status!==200||result.mime!=='image/png'||
     !checkSyntheticBody(result.body))throw Error('synthetic envelope');
  return result.body;
}
const uriPrefix='data:image/png;base64,';
export function syntheticUri(body:string):string{
  return uriPrefix+body;
}
export function checkSyntheticUri(value:unknown):value is string{
  if(typeof value!=='string'||value.length!==uriPrefix.length+count||!value.startsWith(uriPrefix))return false;
  for(let i=0;i<count;i++)if(value.charCodeAt(uriPrefix.length+i)!==pattern.charCodeAt(i%4))return false;
  return true;
}
