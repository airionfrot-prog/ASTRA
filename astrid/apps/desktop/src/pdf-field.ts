// Only byte arrays from local user input; never navigate to embedded links or run PDF programs.
import worker from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
const f=(globalThis as any).AstridField;
f.pdfReader=async(blob:Blob)=>{const p=await import('pdfjs-dist');p.GlobalWorkerOptions.workerSrc=worker;return p.getDocument({data:new Uint8Array(await blob.arrayBuffer()),isEvalSupported:false,useSystemFonts:false,disableFontFace:true,enableXfa:false,standardFontDataUrl:new URL('astrid-pdf-assets/fonts/',document.baseURI).href,cMapUrl:new URL('astrid-pdf-assets/cmaps/',document.baseURI).href,cMapPacked:true}).promise};
