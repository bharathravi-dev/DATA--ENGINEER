/* Auto / Light / Dark switch for the FoodRun lessons. Load in <head> so the saved theme applies before paint. */
(function(){
  var KEY='fr-theme',root=document.documentElement,orig=root.getAttribute('data-theme'),mode='auto';
  try{mode=localStorage.getItem(KEY)||'auto'}catch(e){}
  function apply(m){
    if(m==='light'||m==='dark')root.setAttribute('data-theme',m);
    else if(orig)root.setAttribute('data-theme',orig);
    else root.removeAttribute('data-theme');
  }
  apply(mode);
  function mount(){
    if(document.querySelector('.themesw'))return;
    var w=document.createElement('div');
    w.className='themesw';w.setAttribute('role','group');w.setAttribute('aria-label','Colour theme');
    w.innerHTML=['auto','light','dark'].map(function(m){return '<button type="button" data-m="'+m+'" aria-pressed="'+(m===mode)+'">'+m.charAt(0).toUpperCase()+m.slice(1)+'</button>'}).join('');
    w.addEventListener('click',function(e){
      var b=e.target.closest('[data-m]');if(!b)return;
      mode=b.getAttribute('data-m');try{localStorage.setItem(KEY,mode)}catch(x){}
      apply(mode);
      Array.prototype.forEach.call(w.children,function(c){c.setAttribute('aria-pressed',String(c.getAttribute('data-m')===mode))});
      window.dispatchEvent(new Event('resize'));
    });
    var h=document.querySelector('header .in')||document.querySelector('header')||document.body;
    h.appendChild(w);
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount);else mount();
})();
