window.__ModuleLoader__.load({
  id:'dsh-plugin-music',
  factory(require) {
    const h=require('react').createElement
    function Icon({size=17}){
      return h('svg',{width:size,height:size,viewBox:'0 0 24 24',fill:'none',stroke:'currentColor',strokeWidth:1.7,strokeLinecap:'round',strokeLinejoin:'round','aria-hidden':true},h('path',{d:'M9 17V5l12-2v12M9 9l12-2'}),h('ellipse',{cx:6,cy:17,rx:3,ry:2.5}),h('ellipse',{cx:18,cy:15,rx:3,ry:2.5}))
    }
    function Music(){
      return h('iframe',{src:'/music/',title:'个人音乐',style:{display:'block',width:'100%',height:'100%',flex:'1 1 auto',minHeight:0,border:0}})
    }
    return {inject:['slots'],apply(ctx){
      if(!['127.0.0.1','localhost','[::1]'].includes(location.hostname))return
      ctx.slots.inject('main',()=>ctx.slots.register({name:'main',key:'personal-music'},Music))
      ctx.slots.inject('sidebar.panellist',()=>ctx.slots.register({name:'sidebar.panellist',id:'personal-music',order:32,label:()=> '我的音乐'},Icon))
    }}
  }
})
