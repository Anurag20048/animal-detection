let cameraStream, cameraCycle=0, cameraRequest;
function closeCamera(){
  cameraCycle++;
  cameraRequest?.abort();
  cameraStream?.getTracks().forEach(t=>t.stop());
  cameraStream=null;
  const video=document.getElementById('localVideo');
  if(video){
    video.srcObject=null;
    $('openCamera').disabled=false;
    $('closeCamera').disabled=true;
    $('localState').textContent='Camera off';
    $('localResult').replaceChildren();
  }
}
window.addEventListener('pagehide',closeCamera);
function browserCamera(){
  const section=document.createElement('section');
  section.className='panel';
  section.innerHTML=`<h2>Browser camera</h2>
  <p>Allow camera access to preview video. Sampled frames go to the local detector without saving them. For tracking and history, stop this preview and use the camera controls below.</p>
  <div class="actions"><button id="openCamera">Open camera</button><button class="secondary" id="closeCamera" disabled>Stop camera</button></div>
  <p id="localState" role="status">Camera off</p>
  <div class="grid"><video class="preview" id="localVideo" muted autoplay playsinline></video><div id="localResult"></div></div>`;
  $('content').prepend(section);
  $('closeCamera').onclick=closeCamera;
  $('openCamera').onclick=async()=>{
    closeCamera();
    const cycle=cameraCycle, video=$('localVideo'), status=$('localState');
    $('openCamera').disabled=true;
    $('closeCamera').disabled=false;
    status.textContent='Waiting for camera permission…';
    try{
      if(!navigator.mediaDevices?.getUserMedia)throw Error('Open http://127.0.0.1:8000 in Chrome or Edge.');
      const stream=await navigator.mediaDevices.getUserMedia({video:true,audio:false});
      if(cycle!==cameraCycle){stream.getTracks().forEach(t=>t.stop());return}
      cameraStream=stream;
      stream.getVideoTracks()[0].onended=()=>{if(cycle===cameraCycle){closeCamera();status.textContent='Camera disconnected. Reconnect and try again.'}};
      video.srcObject=stream;
      await video.play();
    }catch(err){
      if(cycle!==cameraCycle)return;
      closeCamera();
      status.textContent=({NotAllowedError:'Camera blocked. Allow camera access in the browser and Windows privacy settings.',NotFoundError:'No webcam found. Check the connection.',NotReadableError:'Camera busy or unavailable. Stop other monitoring and close camera apps.'})[err.name]||err.message;
      return;
    }
    const canvas=document.createElement('canvas');
    while(cycle===cameraCycle){
      try{
        if(!video.videoWidth)throw Error('Camera opened but no frames arrived.');
        canvas.width=Math.min(960,video.videoWidth);
        canvas.height=Math.round(canvas.width*video.videoHeight/video.videoWidth);
        canvas.getContext('2d').drawImage(video,0,0,canvas.width,canvas.height);
        const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',.88));
        if(cycle!==cameraCycle)return;
        const form=new FormData();form.append('file',blob,'camera.jpg');
        if(!$('localResult').children.length)status.textContent='Camera on. Loading detector…';
        cameraRequest=new AbortController();
        const r=await api('/detect/frame',{method:'POST',body:form,signal:cameraRequest.signal});
        if(cycle!==cameraCycle)return;
        const img=new Image(); img.className='preview';img.alt='Latest detection';img.src='data:image/jpeg;base64,'+r.jpeg;
        $('localResult').replaceChildren(img);
        status.textContent=r.items.length?r.items.map(x=>x.class_name+' '+pct(x.confidence)).join(', '):'Camera on. No supported animal found in this frame.';
      }catch(err){if(cycle===cameraCycle)status.textContent='Preview on. Detection stopped. '+err.message;return}
      await new Promise(resolve=>setTimeout(resolve,300));
    }
  };
}
