// SPDX-License-Identifier: GPL-3.0-only
// React commit-bound adapters for managed screen regions and thumbnail pages.
import {useLayoutEffect,useRef,useState} from 'react';
import type {ImageScope} from '../immich/managedFileSession';
import type {ScreenImageOwner,ScreenImageSelection} from '../immich/screenImageOwner';
import type {ViewerSource} from './viewerLifecycle';
import {createGalleryThumbnailPage} from './galleryThumbnailWindow';
import type {ThumbnailTile} from './galleryThumbnailWindow';

export function useScopedRegion(owner:ScreenImageOwner|null,region:string,scope:ImageScope|null){
  const [snapshot,setSnapshot]=useState<{owner:ScreenImageOwner;region:string;result:ScreenImageSelection}|null>(null);
  useLayoutEffect(()=>{
    let active=true;
    setSnapshot(null);
    if(owner)void owner.select(scope).then(result=>{
      if(active)setSnapshot({owner,region,result});
    });
    return ()=>{active=false;};
  },[owner,region,scope]);
  const result=snapshot&&snapshot.owner===owner&&snapshot.region===region?snapshot.result:null;
  return {source:result?.kind==='ready'?result.source:undefined,pending:!!owner&&!result};
}

type PageOwner=ReturnType<typeof createGalleryThumbnailPage>;
export function useScopedThumbnails(source:ViewerSource|undefined,ids:readonly string[],onCleanupFailed:()=>void){
  const key=ids.join(',');
  const current=useRef<{source:ViewerSource;key:string;owner:PageOwner}|null>(null);
  const [snapshot,setSnapshot]=useState<{source:ViewerSource;key:string;tiles:readonly ThumbnailTile[]}|null>(null);
  useLayoutEffect(()=>{
    setSnapshot(null);
    if(!source||!ids.length)return;
    let active=true;
    const owner=createGalleryThumbnailPage(source,{
      change:tiles=>{if(active)setSnapshot({source,key,tiles});},
      cleanupFailed:onCleanupFailed,
    });
    current.current={source,key,owner};
    try{owner.show(ids,0);}
    catch{owner.close();onCleanupFailed();}
    return ()=>{active=false;current.current=null;owner.close();};
  },[source,key]);
  const tiles=snapshot&&snapshot.source===source&&snapshot.key===key?snapshot.tiles:[];
  const images:Record<string,string|null>={};
  for(const tile of tiles){
    if(tile.uri)images[tile.id]=tile.uri;
    else if(tile.state==='failed')images[tile.id]=null;
  }
  return {images,loadFailed:(id:string,uri:string)=>{
    const active=current.current;
    if(active&&active.source===source&&active.key===key)active.owner.loadFailed(id,uri);
  }};
}
