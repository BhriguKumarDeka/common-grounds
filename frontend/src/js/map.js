import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

// Fix default Leaflet icon paths in Vite bundler
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png',
  iconUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png',
  shadowUrl: 'https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png',
});

// CARTO's browser key is public by design; restrict it to this site's domains.
export const CARTO_API_KEY = (typeof window !== 'undefined' && window.CARTO_API_KEY) || '';
const TILES = {
  voyager: 'https://basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png',
  osm: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
  cartoAttribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/attributions">CARTO</a>',
  osmAttribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
};

function isDarkMode() {
  return document.documentElement.classList.contains('dark');
}

function getTileLayer() {
  if (CARTO_API_KEY) {
    return L.tileLayer(`${TILES.voyager}?key=${encodeURIComponent(CARTO_API_KEY)}`, {
      maxZoom: 20,
      attribution: TILES.cartoAttribution,
    });
  }
  return L.tileLayer(TILES.osm, {
    maxZoom: 19,
    attribution: TILES.osmAttribution,
  });
}

function sanitizePopupUrl(rawUrl) {
  if (typeof rawUrl !== 'string' || !rawUrl.startsWith('/')) {
    return '#';
  }
  return rawUrl.startsWith('//') ? '#' : rawUrl;
}

function buildMarkerPopup(item) {
  const isDark = isDarkMode();
  const titleColor = isDark ? '#f4f4f5' : '#09090b';
  const tagColor = isDark ? '#a1a1aa' : '#71717a';

  const wrapper = document.createElement('div');
  wrapper.className = 'p-3 text-xs space-y-1.5';
  wrapper.style.cssText = "min-width: 180px; max-width: 240px; font-family: 'Quicksand', sans-serif;";

  const header = document.createElement('div');
  header.style.cssText = 'display: flex; align-items: center; justify-content: space-between; gap: 4px;';

  const typeBadge = document.createElement('span');
  typeBadge.style.cssText = `font-size: 10px; font-weight: 700; color: ${tagColor};`;
  typeBadge.textContent = item.type === 'challenge' ? 'Challenge' : 'Report';

  const catBadge = document.createElement('span');
  catBadge.style.cssText = 'font-size: 10px; opacity: 0.6;';
  catBadge.textContent = item.category || '';

  header.append(typeBadge, catBadge);

  const heading = document.createElement('h4');
  heading.style.cssText = `font-weight: 700; font-size: 12px; line-height: 1.3; margin: 0; color: ${titleColor};`;
  heading.textContent = item.title || '';

  const desc = document.createElement('p');
  desc.style.cssText = 'font-size: 11px; opacity: 0.75; margin: 2px 0 6px 0; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;';
  desc.textContent = item.description || '';

  const link = document.createElement('a');
  link.href = sanitizePopupUrl(item.url);
  link.style.cssText = `display: inline-block; font-size: 11px; font-weight: 600; color: ${titleColor}; text-decoration: underline;`;
  link.textContent = 'View details \u2192';

  wrapper.append(header, heading, desc, link);
  return wrapper;
}

function showMapUnavailable(el) {
  el.replaceChildren();
  const message = document.createElement('p');
  message.className = 'map-provider-message';
  message.setAttribute('role', 'status');
  message.textContent = 'Map preview is unavailable. Add CARTO_API_KEY to the local environment and restart the web service.';
  el.append(message);
}

function createCustomIcon(type = 'challenge') {
  const fill = type === 'challenge' ? '#0798e8' : '#f2c94c';
  const html = `<span class="civic-map-pin" style="--map-pin-color:${fill}"><svg viewBox="0 0 24 30" aria-hidden="true"><path d="M12 29S1.5 17.2 1.5 11.8a10.5 10.5 0 1 1 21 0C22.5 17.2 12 29 12 29Z"/><circle cx="12" cy="11.5" r="3.5"/></svg></span>`;
  return L.divIcon({
    className: 'civic-map-pin-icon',
    html,
    iconSize: [30, 38],
    iconAnchor: [15, 35],
    popupAnchor: [0, -34],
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
  const tileLayer = getTileLayer();
  if (!tileLayer) {
    showMapUnavailable(el);
    return null;
  }

  const defaultCenter = items.length > 0 && items[0].lat && items[0].lng
    ? [items[0].lat, items[0].lng]
    : [28.5535, 77.1942]; // Default Delhi Hauz Khas baseline

  const map = L.map(el, {
    zoomControl: false,
    scrollWheelZoom: true,
  }).setView(defaultCenter, 14);

  L.control.zoom({ position: 'bottomright' }).addTo(map);

  tileLayer.addTo(map);

  const bounds = L.latLngBounds();

  items.forEach((item) => {
    if (!item.lat || !item.lng) return;

    const latLng = [parseFloat(item.lat), parseFloat(item.lng)];
    bounds.extend(latLng);

    const icon = createCustomIcon(item.type);
    const marker = L.marker(latLng, { icon }).addTo(map);

    marker.bindPopup(buildMarkerPopup(item), {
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
  const tileLayer = getTileLayer();
  if (!tileLayer) {
    showMapUnavailable(el);
    return null;
  }

  const startCenter = (initialLat && initialLng) 
    ? [parseFloat(initialLat), parseFloat(initialLng)]
    : [28.5535, 77.1942];

  const map = L.map(el, {
    zoomControl: true,
  }).setView(startCenter, 15);

  tileLayer.addTo(map);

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
  const tileLayer = getTileLayer();
  if (!tileLayer) {
    showMapUnavailable(el);
    return null;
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

  tileLayer.addTo(map);
  L.marker(latLng, { icon: createCustomIcon('challenge') }).addTo(map);

  el._leaflet_map = map;
  return map;
}
