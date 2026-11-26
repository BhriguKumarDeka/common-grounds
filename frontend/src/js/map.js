import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

// Fix default Leaflet icon paths in Vite bundler
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
  iconUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
  shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
});

// CARTO's keyed raster endpoint. Keep the public key in Django settings so the
// same configuration is used by maps across the site.
export const CARTO_API_KEY = (typeof window !== 'undefined' && window.CARTO_API_KEY) || '';
const TILES = {
  voyager: 'https://basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png',
  fallback: 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/attributions">CARTO</a>',
};

function isDarkMode() {
  return document.documentElement.classList.contains('dark');
}

function getTileLayer() {
  const hasCartoKey = Boolean(CARTO_API_KEY);
  const url = hasCartoKey
    ? `${TILES.voyager}?key=${encodeURIComponent(CARTO_API_KEY)}`
    : TILES.fallback;
  const attribution = hasCartoKey
    ? TILES.attribution
    : '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';
  return L.tileLayer(url, {
    maxZoom: 19,
    subdomains: hasCartoKey ? '' : 'abc',
    attribution,
  });
}

function createCustomIcon(type = 'challenge') {
  const isDark = isDarkMode();
  // Clean monochrome markers
  const bg = type === 'challenge' 
    ? (isDark ? '#ffffff' : '#09090b') 
    : '#71717a';
  const dotColor = type === 'challenge' 
    ? (isDark ? '#09090b' : '#ffffff') 
    : '#ffffff';
  const border = isDark ? '2px solid rgba(0,0,0,0.8)' : '2px solid rgba(255,255,255,0.9)';

  const html = `
    <div style="background: ${bg}; width: 26px; height: 26px; border-radius: 50%; display: flex; align-items: center; justify-content: center; box-shadow: 0 4px 12px rgba(0,0,0,0.3); border: ${border};">
      <div style="width: 7px; height: 7px; border-radius: 50%; background: ${dotColor};"></div>
    </div>
  `;
  return L.divIcon({
    className: 'custom-map-marker',
    html: html,
    iconSize: [26, 26],
    iconAnchor: [13, 13],
    popupAnchor: [0, -13],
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

  getTileLayer().addTo(map);

  const bounds = L.latLngBounds();

  items.forEach((item) => {
    if (!item.lat || !item.lng) return;

    const latLng = [parseFloat(item.lat), parseFloat(item.lng)];
    bounds.extend(latLng);

    const icon = createCustomIcon(item.type);
    const marker = L.marker(latLng, { icon }).addTo(map);

    const isDark = isDarkMode();
    const titleColor = isDark ? '#f4f4f5' : '#09090b';
    const tagColor = isDark ? '#a1a1aa' : '#71717a';

    const popupHtml = `
      <div class="p-3 text-xs space-y-1.5" style="min-width: 180px; max-width: 240px; font-family: 'Quicksand', sans-serif;">
        <div style="display: flex; align-items: center; justify-content: space-between; gap: 4px;">
          <span style="font-size: 10px; font-weight: 700; color: ${tagColor};">
            ${item.type === 'challenge' ? 'Challenge' : 'Report'}
          </span>
          <span style="font-size: 10px; opacity: 0.6;">${item.category || ''}</span>
        </div>
        <h4 style="font-weight: 700; font-size: 12px; line-height: 1.3; margin: 0; color: ${titleColor};">${item.title}</h4>
        <p style="font-size: 11px; opacity: 0.75; margin: 2px 0 6px 0; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;">${item.description || ''}</p>
        <a href="${item.url}" style="display: inline-block; font-size: 11px; font-weight: 600; color: ${titleColor}; text-decoration: underline;">View details &rarr;</a>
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
        icon: createCustomIcon('report'),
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
  L.marker(latLng, { icon: createCustomIcon('challenge') }).addTo(map);

  el._leaflet_map = map;
  return map;
}
