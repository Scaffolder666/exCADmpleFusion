/* Blender's own icons for the clip cards, from the Studio's blender_icons.js (branch history-based-studio), as
   pictures the player can load without bpy.data: b'EXIMG1', width, height, then zlib RGBA from the bottom row up.
   node make_clip_icons.js path/to/blender_icons.js */
const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),zlib=require('zlib');
const SIZE=128,OUT=path.join(__dirname,'../src/native_tutorial/tutorial/visuals/icons');
const icons=new Function(fs.readFileSync(process.argv[2],'utf8')+';return BLENDER_ICONS')();
(async()=>{
  const browser=await chromium.launch(),page=await browser.newPage();fs.mkdirSync(OUT,{recursive:true});
  for(const [name,icon] of Object.entries(icons)){
    if(/Mode$|^view$|^Add |^Screw/.test(name))continue;     // not on the cards
    const rgba=await page.evaluate(async([icon,size])=>{
      const svg=`<svg xmlns="http://www.w3.org/2000/svg" viewBox="${icon.box}" width="${size}" height="${size}">${icon.svg}</svg>`;
      const image=new Image();image.src='data:image/svg+xml,'+encodeURIComponent(svg);await image.decode();
      const c=document.createElement('canvas');c.width=c.height=size;const g=c.getContext('2d');
      g.translate(0,size);g.scale(1,-1);g.drawImage(image,0,0,size,size);
      return [...g.getImageData(0,0,size,size).data]},[icon,SIZE]);
    const head=Buffer.alloc(14);head.write('EXIMG1','latin1');head.writeUInt32LE(SIZE,6);head.writeUInt32LE(SIZE,10);
    fs.writeFileSync(path.join(OUT,name.replace('*',' modifier').replace(' ','_').toLowerCase()+'.icon'),Buffer.concat([head,zlib.deflateSync(Buffer.from(rgba),{level:9})]));
  }
  await browser.close();
})();
