import json

from PySide6.QtCore import QObject, Signal, Slot, QUrl
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineWidgets import QWebEngineView

HTML = """<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script src="qrc:///qtwebchannel/qwebchannel.js"></script>
<style>html,body,#map{height:100%;margin:0}</style></head><body><div id="map"></div>
<script>
var map=L.map('map').setView([40.0,-3.7],6), layer=L.layerGroup().addTo(map), sel=null, bridge=null;
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'&copy; OpenStreetMap'}).addTo(map);
new QWebChannel(qt.webChannelTransport,function(c){bridge=c.objects.bridge;});
map.on('click',function(e){
  if(sel)map.removeLayer(sel); sel=L.circleMarker(e.latlng,{color:'red'}).addTo(map);
  if(bridge)bridge.mapClicked(e.latlng.lat,e.latlng.lng);
});
function setOngs(list){
  layer.clearLayers();
  list.forEach(function(o){ if(o.lat==null)return;
    L.marker([o.lat,o.lon]).addTo(layer).bindPopup('<b>'+o.nombre+'</b><br>'+o.ambito+'<br>'+o.municipio);});
}
</script></body></html>"""


class _Bridge(QObject):
    clicked = Signal(float, float)

    @Slot(float, float)
    def mapClicked(self, lat, lon):
        self.clicked.emit(lat, lon)


class MapWidget(QWebEngineView):
    clicked = Signal(float, float)

    def __init__(self):
        super().__init__()
        self._bridge = _Bridge()
        self._bridge.clicked.connect(self.clicked)
        self._channel = QWebChannel(self.page())
        self._channel.registerObject("bridge", self._bridge)
        self.page().setWebChannel(self._channel)
        self._ready = False
        self._pending = "[]"
        self.loadFinished.connect(self._on_loaded)
        self.setHtml(HTML, QUrl("https://localhost/"))

    def _on_loaded(self, ok):
        self._ready = ok
        self.set_ongs_json(self._pending)

    def set_ongs(self, ongs) -> None:
        data = [{"nombre": o.nombre, "ambito": o.ambito, "municipio": o.municipio,
                 "lat": o.lat, "lon": o.lon} for o in ongs]
        self.set_ongs_json(json.dumps(data))

    def set_ongs_json(self, js: str) -> None:
        self._pending = js
        if self._ready:
            self.page().runJavaScript(f"setOngs({js})")
