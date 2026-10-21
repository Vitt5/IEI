import json

from PySide6.QtCore import QFile, QIODevice, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineWidgets import QWebEngineView

from ongfinder.models import AMBITOS
from ongfinder.ui import theme

HTML = """<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<link rel="stylesheet" href="https://unpkg.com/leaflet.markercluster@1.5.3/dist/MarkerCluster.css"/>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script src="https://unpkg.com/leaflet.markercluster@1.5.3/dist/leaflet.markercluster.js"></script>
<script>/*QWEBCHANNEL*/</script>
<style>
:root{--bg:@BG;--surface:@SURFACE;--border:@BORDER;--text:@TEXT;--text2:@TEXT_2;--text3:@TEXT_3;--accent:@ACCENT;
  --glass:rgba(23,23,23,.74);--line:rgba(255,255,255,.08)}
*{box-sizing:border-box}
html,body,#map{height:100%;margin:0;background:var(--bg);color:var(--text);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;-webkit-font-smoothing:antialiased}
.mono{font-family:"SF Mono",Menlo,Consolas,monospace;letter-spacing:.08em;text-transform:uppercase}
.leaflet-container{background:var(--bg);font:inherit}
/* Teselas de OSM oscurecidas: los mapas oscuros con teselas propias (CARTO, Stadia) piden API key */
#map.dark .leaflet-tile-pane{filter:invert(1) hue-rotate(180deg) grayscale(.9) brightness(.82) contrast(.92)}
/* Viñeta suave en los bordes */
#vignette{position:absolute;inset:0;pointer-events:none;z-index:450;
  box-shadow:inset 0 0 140px rgba(0,0,0,.6),inset 0 0 0 1px rgba(255,255,255,.03)}

.glass{position:absolute;z-index:1000;background:var(--glass);border:1px solid var(--line);border-radius:10px;
  backdrop-filter:blur(16px) saturate(140%);-webkit-backdrop-filter:blur(16px) saturate(140%);
  box-shadow:0 10px 30px rgba(0,0,0,.45)}
#stats{top:14px;left:14px;display:flex;padding:10px 4px}
#stats>div{padding:0 14px}
#stats>div+div{border-left:1px solid var(--line)}
#stats .k{font-size:9.5px;color:var(--text3)}
#stats .v{font-size:19px;font-weight:500;margin-top:3px;font-variant-numeric:tabular-nums}
#seg{top:14px;right:14px;display:flex;gap:2px;padding:3px}
#seg button{all:unset;cursor:pointer;padding:6px 12px;border-radius:7px;font-size:12px;color:var(--text2);transition:.15s}
#seg button:hover{color:var(--text)}
#seg button.on{background:rgba(255,255,255,.09);color:var(--text);box-shadow:inset 0 0 0 1px var(--line)}
#legend{bottom:14px;left:14px;padding:12px 14px;min-width:190px;max-width:260px;display:none}
#legend .row{display:flex;align-items:center;gap:9px;font-size:12px;color:var(--text2);margin-top:7px;cursor:default}
#legend .row b{margin-left:auto;padding-left:16px;font:500 11px "SF Mono",Menlo,monospace;color:var(--text)}
.dot{width:8px;height:8px;border-radius:50%;flex:none}
#tools{bottom:14px;right:14px;display:flex;flex-direction:column;overflow:hidden}
#tools button{all:unset;width:34px;height:34px;display:grid;place-items:center;cursor:pointer;color:var(--text2);transition:.15s}
#tools button:hover{color:var(--text);background:rgba(255,255,255,.06)}
#tools button+button{border-top:1px solid var(--line)}
#tools svg{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}

/* Marcadores */
.pin{background:none;border:none}
.pin span{display:block;width:12px;height:12px;margin:7px;border-radius:50%;background:var(--c);
  border:2px solid #0e0e0e;transition:transform .18s cubic-bezier(.3,1.5,.6,1),box-shadow .18s;
  box-shadow:0 0 0 4px color-mix(in srgb,var(--c) 22%,transparent),0 3px 10px rgba(0,0,0,.65)}
.pin:hover span{transform:scale(1.3)}
.pin.active span{transform:scale(1.45);
  box-shadow:0 0 0 5px color-mix(in srgb,var(--c) 32%,transparent),0 0 22px 2px var(--c)}
.pin.active::after{content:'';position:absolute;left:3px;top:3px;width:20px;height:20px;border-radius:50%;
  border:2px solid var(--c);animation:pulse 1.6s ease-out infinite;pointer-events:none}
@keyframes pulse{from{transform:scale(.6);opacity:.9}to{transform:scale(2.4);opacity:0}}

/* Grupos de marcadores */
.cl{background:none;border:none}
.cl div{width:100%;height:100%;border-radius:50%;display:grid;place-items:center;
  background:radial-gradient(circle at 50% 35%,rgba(62,207,142,.32),rgba(62,207,142,.12));
  border:1px solid rgba(62,207,142,.6);color:#e3fcef;font:600 12px "SF Mono",Menlo,monospace;
  box-shadow:0 0 0 6px rgba(62,207,142,.08),0 8px 20px rgba(0,0,0,.55);transition:transform .15s}
.cl:hover div{transform:scale(1.08)}

/* Ficha emergente */
.leaflet-popup-content-wrapper{background:rgba(26,26,26,.96);color:var(--text);border:1px solid var(--border);
  border-radius:12px;box-shadow:0 20px 50px rgba(0,0,0,.65);backdrop-filter:blur(14px)}
.leaflet-popup-tip{background:rgba(26,26,26,.96);border:1px solid var(--border);box-shadow:none}
.leaflet-popup-content{margin:16px 18px 14px;width:250px!important;font-size:13px;line-height:1.45}
.leaflet-container a.leaflet-popup-close-button{color:var(--text3);top:8px;right:8px;font-size:18px}
.leaflet-container a.leaflet-popup-close-button:hover{color:var(--text)}
.pp .tag{display:inline-block;font:500 10px "SF Mono",Menlo,monospace;letter-spacing:.08em;padding:2px 8px;
  border-radius:999px;border:1px solid}
.pp .t{font-size:15px;font-weight:600;margin:9px 0 4px;letter-spacing:-.01em}
.pp .s{color:var(--text2)}
.pp .d{color:var(--text3);margin-top:8px;font-size:12px}
.pp .f{display:flex;justify-content:space-between;align-items:center;margin-top:12px;padding-top:10px;
  border-top:1px solid var(--border)}
.pp .src{font:10px "SF Mono",Menlo,monospace;letter-spacing:.06em;text-transform:uppercase;color:var(--text3)}
.pp a{color:var(--accent);text-decoration:none;font-size:12px;font-weight:500}
.pp a:hover{text-decoration:underline}

.leaflet-control-attribution{background:rgba(23,23,23,.6)!important;color:var(--text3);font-size:10px;
  border-top-left-radius:6px;margin-right:62px!important}
.leaflet-control-attribution a{color:var(--text2)}
</style></head><body>
<div id="map" class="dark"></div>
<div id="vignette"></div>
<div id="stats" class="glass">
  <div><div class="k mono">ONG</div><div class="v" id="sN">0</div></div>
  <div><div class="k mono">Tipos</div><div class="v" id="sT">0</div></div>
  <div><div class="k mono">Provincias</div><div class="v" id="sP">0</div></div>
</div>
<div id="seg" class="glass"><button id="bDark" class="on">Mapa</button><button id="bSat">Satélite</button></div>
<div id="legend" class="glass"><div class="mono" style="font-size:9.5px;color:var(--text3)">Tipos</div><div id="lg"></div></div>
<div id="tools" class="glass">
  <button id="zIn" title="Acercar"><svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg></button>
  <button id="zOut" title="Alejar"><svg viewBox="0 0 24 24"><path d="M5 12h14"/></svg></button>
  <button id="zFit" title="Ver todas"><svg viewBox="0 0 24 24"><path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/></svg></button>
</div>
<script>
function $(id){return document.getElementById(id);}
var map=L.map('map',{zoomControl:false,zoomSnap:.5,wheelPxPerZoomLevel:90}).setView([39.8,-3.2],6);
var base={
  dark:L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'&copy; OpenStreetMap'}),
  sat:L.layerGroup([
    L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
      {maxZoom:19,attribution:'&copy; Esri'}),
    L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}',
      {maxZoom:19})])
};
base.dark.addTo(map);
function setBase(k){
  map.removeLayer(k==='sat'?base.dark:base.sat); base[k].addTo(map);
  $('map').classList.toggle('dark',k!=='sat');
  $('bDark').classList.toggle('on',k!=='sat'); $('bSat').classList.toggle('on',k==='sat');
}
$('bDark').onclick=function(){setBase('dark');}; $('bSat').onclick=function(){setBase('sat');};
$('zIn').onclick=function(){map.zoomIn();}; $('zOut').onclick=function(){map.zoomOut();};
$('zFit').onclick=function(){fitAll();};

// Si no carga el plugin de agrupación (sin red), se usan marcadores sueltos
var cluster=L.markerClusterGroup?L.markerClusterGroup({showCoverageOnHover:false,maxClusterRadius:46,
  spiderfyDistanceMultiplier:1.6,iconCreateFunction:function(c){
    var n=c.getChildCount(), s=n<10?34:n<100?42:50;
    return L.divIcon({html:'<div>'+n+'</div>',className:'cl',iconSize:[s,s]});}}):L.featureGroup();
map.addLayer(cluster);
var centro=L.featureGroup().addTo(map), markers=[], active=null, bridge=null;
new QWebChannel(qt.webChannelTransport,function(c){bridge=c.objects.bridge;});
map.on('click',function(e){ if(bridge)bridge.mapClicked(e.latlng.lat,e.latlng.lng); });
document.addEventListener('click',function(e){
  var a=e.target.closest&&e.target.closest('a[data-web]');
  if(a){e.preventDefault(); if(bridge)bridge.openUrl(a.getAttribute('data-web'));}
});
function esc(s){return String(s==null?'':s).replace(/[&<>"']/g,function(c){
  return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
function pin(color){return L.divIcon({className:'pin',html:'<span style="--c:'+color+'"></span>',
  iconSize:[26,26],iconAnchor:[13,13],popupAnchor:[0,-10]});}
function popup(o){
  var loc=o.localidad+(o.provincia&&o.provincia!==o.localidad?' ('+o.provincia+')':'');
  return '<div class="pp"><span class="tag" style="color:'+o.color+';border-color:'+o.color+'66;background:'+o.color+'1f">'+
    esc(o.ambito).toUpperCase()+'</span><div class="t">'+esc(o.nombre)+'</div>'+
    (o.direccion?'<div class="s">'+esc(o.direccion)+'</div>':'')+
    '<div class="s">'+esc(loc)+(o.codigo_postal?' · '+esc(o.codigo_postal):'')+'</div>'+
    (o.descripcion?'<div class="d">'+esc(o.descripcion)+'</div>':'')+
    '<div class="f"><span class="src">'+esc(o.contacto)+'</span>'+
    (o.url?'<a href="#" data-web="'+esc(o.url)+'">Visitar web ↗</a>':'')+'</div></div>';
}
function setActive(m){
  if(active&&active._icon)active._icon.classList.remove('active');
  active=m; if(m&&m._icon)m._icon.classList.add('active');
}
function setOngs(list,fit){
  cluster.clearLayers(); markers=[]; active=null;
  var tipos={}, provs={}, n=0;
  list.forEach(function(o,i){
    if(o.latitud==null){markers.push(null);return;}
    n++; if(o.provincia)provs[o.provincia]=1;
    (tipos[o.ambito]=tipos[o.ambito]||{c:o.color,n:0}).n++;
    var m=L.marker([o.latitud,o.longitud],{icon:pin(o.color),riseOnHover:true,title:o.nombre})
      .bindPopup(popup(o),{maxWidth:290,autoPanPadding:[60,60]});
    m.on('click',function(){ setActive(m); if(bridge)bridge.markerClicked(i); });
    m.on('popupclose',function(){ if(active===m)setActive(null); });
    markers.push(m); cluster.addLayer(m);
  });
  $('sN').textContent=n; $('sT').textContent=Object.keys(tipos).length; $('sP').textContent=Object.keys(provs).length;
  var keys=Object.keys(tipos).sort(function(a,b){return tipos[b].n-tipos[a].n;});
  $('lg').innerHTML=keys.map(function(k){return '<div class="row"><span class="dot" style="background:'+
    tipos[k].c+';box-shadow:0 0 8px '+tipos[k].c+'"></span>'+esc(k)+'<b>'+tipos[k].n+'</b></div>';}).join('');
  $('legend').style.display=keys.length?'block':'none';
  if(fit)fitAll();
}
function fitAll(){
  var b=cluster.getBounds();
  if(b.isValid())map.flyToBounds(b,{padding:[80,80],maxZoom:12,duration:.9});
  else map.flyTo([39.8,-3.2],6,{duration:.9});
}
function focusOng(i){
  var m=markers[i]; if(!m)return;
  var open=function(){ m.openPopup(); setActive(m); };
  if(cluster.zoomToShowLayer)cluster.zoomToShowLayer(m,open); else{map.flyTo(m.getLatLng(),12,{duration:.7}); open();}
}
function setCenter(lat,lon,km){
  centro.clearLayers();
  L.circle([lat,lon],{radius:km*1000,color:'@ACCENT',weight:1.2,dashArray:'5 6',fillColor:'@ACCENT',
    fillOpacity:.07,interactive:false}).addTo(centro);
  L.marker([lat,lon],{interactive:false,icon:L.divIcon({className:'pin active',
    html:'<span style="--c:#ffffff"></span>',iconSize:[26,26],iconAnchor:[13,13]})}).addTo(centro);
  map.flyToBounds(centro.getBounds(),{padding:[60,60],duration:.8});
}
function clearCenter(){centro.clearLayers();}
</script></body></html>"""


def _qwebchannel_js() -> str:
    # Se incrusta en el HTML porque una página con origen https:// no puede cargar recursos qrc://
    f = QFile(":/qtwebchannel/qwebchannel.js")
    if not f.open(QIODevice.OpenModeFlag.ReadOnly):
        return ""
    try:
        return bytes(f.readAll().data()).decode("utf-8")
    finally:
        f.close()


def _html() -> str:
    html = HTML
    for k in ("SURFACE_HOVER", "SURFACE", "BORDER", "TEXT_2", "TEXT_3", "TEXT", "ACCENT", "BG"):
        html = html.replace("@" + k, getattr(theme, k))
    return html.replace("/*QWEBCHANNEL*/", _qwebchannel_js())


class _Bridge(QObject):
    clicked = Signal(float, float)
    marker_clicked = Signal(int)

    @Slot(float, float)
    def mapClicked(self, lat, lon):
        self.clicked.emit(lat, lon)

    @Slot(int)
    def markerClicked(self, i):
        self.marker_clicked.emit(i)

    @Slot(str)
    def openUrl(self, url):
        # Los enlaces de las fichas se abren en el navegador, no dentro del mapa
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        QDesktopServices.openUrl(QUrl(url))


class MapWidget(QWebEngineView):
    clicked = Signal(float, float)
    marker_clicked = Signal(int)

    def __init__(self):
        super().__init__()
        self.page().setBackgroundColor(QColor(theme.BG))
        self._bridge = _Bridge()
        self._bridge.clicked.connect(self.clicked)
        self._bridge.marker_clicked.connect(self.marker_clicked)
        self._channel = QWebChannel(self.page())
        self._channel.registerObject("bridge", self._bridge)
        self.page().setWebChannel(self._channel)
        self._ready = False
        self._pending: list[str] = []
        self.loadFinished.connect(self._on_loaded)
        self.setHtml(_html(), QUrl("https://localhost/"))

    def _on_loaded(self, ok):
        self._ready = ok
        for js in self._pending:
            self.page().runJavaScript(js)
        self._pending.clear()

    def _run(self, js: str) -> None:
        if self._ready:
            self.page().runJavaScript(js)
        else:
            self._pending.append(js)

    def set_ongs(self, ongs, fit: bool = True) -> None:
        campos = ("nombre", "descripcion", "direccion", "codigo_postal", "url", "contacto", "latitud", "longitud")
        data = []
        for o in ongs:
            ambito = AMBITOS.get(o.ambito, o.ambito)
            data.append({**{c: getattr(o, c) for c in campos}, "ambito": ambito, "color": theme.ambito_color(ambito),
                         "localidad": o.localidad.nombre, "provincia": o.localidad.provincia.nombre})
        self._run(f"setOngs({json.dumps(data)}, {json.dumps(fit)})")

    def focus(self, i: int) -> None:
        self._run(f"focusOng({i})")

    def set_center(self, lat: float, lon: float, km: float) -> None:
        self._run(f"setCenter({lat}, {lon}, {km})")

    def clear_center(self) -> None:
        self._run("clearCenter()")
