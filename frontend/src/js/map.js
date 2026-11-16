import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

// Fix default Leaflet icon paths in Vite bundler
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
  iconUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
  shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
});

// Tile Layer URLs (Free, no API key needed, modern minimal aesthetic)
const TILES = {
  light: 'https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png',
  dark: 'https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png',
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/attributions">CARTO</a>',
};

function isDarkMode() {
  return document.documentElement.classList.contains('dark');
}

function getTileLayer() {
  const url = isDarkMode() ? TILES.dark : TILES.light;
  return L.tileLayer(url, {
    maxZoom: 19,
    subdomains: 'abcd',
    attribution: TILES.attribution,
  });
}

function createCustomIcon(color = 'emerald', iconType = 'challenge') {
  const bgClass = color === 'emerald' 
    ? 'background: linear-gradient(135deg, #059669, #10b981);' 
    : color === 'amber'
    ? 'background: linear-gradient(135deg, #d97706, #f59e0b);'
    : 'background: linear-gradient(135deg, #0d9488, #14b8a6);';

  const html = `
    <div style="${bgClass} width: 28px; height: 28px; border-radius: 50%; display: flex; align-items: center; justify-content: center; box-shadow: 0 4px 14px rgba(0,0,0,0.25); border: 2px solid rgba(255,255,255,0.9);">
      <div style="width: 8px; height: 8px; border-radius: 50%; background: white;"></div>
    </div>
  `;
  return L.divIcon({
    className: 'custom-map-marker',
    html: html,
    iconSize: [28, 28],
    iconAnchor: [14, 14],
    popupAnchor: [0, -14],
  });
}

/**
 * Initializes the Interactive Neighborhood Radar Map
 * @param {string|HTMLElement} container
 * @param {Array} items
 */
export function initNeighborhoodRadar(container, items = []) {
  const el = typeof container === 'string' ? document.getElementById(container) : container;
  if (!el) return null;

  if (el._leaflet_map) {
    el._leaflet_map.remove();
  }

  const defaultCenter = items.length > 0 && items[0].lat && items[0].lng
    ? [items[0].lat, items[0].lng]
    : [28.5535, 77.1942]; // Default Delhi Hauz Khas baseline

  const map = L.map(el, {
    zoomControl: false,
    scrollWheelZoom: true,
  }).setView(defaultCenter, 14);

  L.control.zoom({ position: 'bottomright' }).addTo(map);

  let currentTileLayer = getTileLayer().addTo(map);

  // Watch for theme changes to swap tiles live
  const observer = new MutationObserver(() => {
    map.removeLayer(currentTileLayer);
    currentTileLayer = getTileLayer().addTo(map);
  });
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });

  const bounds = L.latLngBounds();

  items.forEach((item) => {
    if (!item.lat || !item.lng) return;

    const latLng = [parseFloat(item.lat), parseFloat(item.lng)];
    bounds.extend(latLng);

    const icon = createCustomIcon(
      item.type === 'challenge' ? 'emerald' : 'amber',
      item.type
    );

    const marker = L.marker(latLng, { icon }).addTo(map);

    const popupHtml = `
      <div class="p-3 text-xs space-y-1.5" style="min-width: 180px; max-width: 240px; font-family: 'Plus Jakarta Sans', sans-serif;">
        <div style="display: flex; align-items: center; justify-content: space-between; gap: 4px;">
          <span style="font-size: 10px; font-weight: 700; text-transform: uppercase; color: ${item.type === 'challenge' ? '#059669' : '#d97706'};">
            ${item.type === 'challenge' ? 'Challenge' : 'Problem Report'}
          </span>
          <span style="font-size: 10px; opacity: 0.6;">${item.category || ''}</span>
        </div>
        <h4 style="font-weight: 700; font-size: 12px; line-height: 1.3; margin: 0; color: #111827;">${item.title}</h4>
        <p style="font-size: 11px; opacity: 0.75; margin: 2px 0 6px 0; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;">${item.description || ''}</p>
        <a href="${item.url}" style="display: inline-block; font-size: 11px; font-weight: 600; color: #059669; text-decoration: none;">View details &rarr;</a>
      </div>
    `;

    marker.bindPopup(popupHtml, {
      className: 'fog-map-popup',
      closeButton: false,
    });
  });

  if (items.length > 1) {
    map.fitBounds(bounds, { padding: [30, 30] });
  }

  el._leaflet_map = map;
  return map;
}

/**
 * Initializes the Location Pin Picker for post creation forms
 */
export function initLocationPicker(containerId, latInputId, lngInputId, initialLat = null, initialLng = null) {
  const el = document.getElementById(containerId);
  const latInput = document.getElementById(latInputId);
  const lngInput = document.getElementById(lngInputId);
  if (!el || !latInput || !lngInput) return null;

  if (el._leaflet_map) {
    el._leaflet_map.remove();
  }

  const startCenter = (initialLat && initialLng) 
    ? [parseFloat(initialLat), parseFloat(initialLng)]
    : [28.5535, 77.1942];

  const map = L.map(el, {
    zoomControl: true,
  }).setView(startCenter, 15);

  let currentTileLayer = getTileLayer().addTo(map);

  let pinMarker = null;

  function setPin(lat, lng) {
    latInput.value = lat.toFixed(6);
    lngInput.value = lng.toFixed(6);

    if (pinMarker) {
      pinMarker.setLatLng([lat, lng]);
    } else {
      pinMarker = L.marker([lat, lng], {
        draggable: true,
        icon: createCustomIcon('amber'),
      }).addTo(map);

      pinMarker.on('dragend', (e) => {
        const pos = e.target.getLatLng();
        latInput.value = pos.lat.toFixed(6);
        lngInput.value = pos.lng.toFixed(6);
      });
    }
  }

  if (initialLat && initialLng) {
    setPin(parseFloat(initialLat), parseFloat(initialLng));
  }

  map.on('click', (e) => {
    setPin(e.latlng.lat, e.latlng.lng);
  });

  el._leaflet_map = map;
  return { map, setPin };
}

/**
 * Mini Map for displaying post location directly inside feed cards
 */
export function initMiniMap(container, lat, lng) {
  const el = typeof container === 'string' ? document.getElementById(container) : container;
  if (!el) return null;

  if (el._leaflet_map) {
    el._leaflet_map.remove();
  }

  const latLng = [parseFloat(lat), parseFloat(lng)];
  const map = L.map(el, {
    zoomControl: false,
    attributionControl: false,
    dragging: false,
    touchZoom: false,
    doubleClickZoom: false,
    scrollWheelZoom: false,
  }).setView(latLng, 15);

  getTileLayer().addTo(map);
  L.marker(latLng, { icon: createCustomIcon('emerald') }).addTo(map);

  el._leaflet_map = map;
  return map;
}
