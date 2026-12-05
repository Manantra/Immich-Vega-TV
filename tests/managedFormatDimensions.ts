// SPDX-License-Identifier: GPL-3.0-only
// Test-only onLoad dimension check for a 640x360 contain-mode image.
// The fixture fingerprint checks the original encoded bytes separately.
export function validDisplaySize(w:unknown,h:unknown,width:number,height:number):boolean{
  if(typeof w!=='number'||typeof h!=='number'||!Number.isSafeInteger(w)||!Number.isSafeInteger(h)||
     !Number.isSafeInteger(width)||!Number.isSafeInteger(height)||width<1||height<1)return false;
  const scale=Math.min(1,640/width,360/height);
  return w>=Math.floor(width*scale)&&h>=Math.floor(height*scale)&&w<=width&&h<=height&&
    Math.abs(w*height-h*width)<=Math.max(width,height);
}
