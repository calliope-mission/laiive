# Third-party notices

laiive is proprietary (see [LICENSE](LICENSE)). It is built on open-source components that keep
their own licences. None of them is copyleft in a way that binds laiive's own code.

## Shipped to the browser (frontend bundle)

| Component | Licence |
| --- | --- |
| react, react-dom, react-router-dom | MIT |
| @supabase/supabase-js | MIT |
| @tanstack/react-query | MIT |
| sonner, tailwind-merge | MIT |
| dompurify | Apache-2.0 (dual MPL-2.0 / Apache-2.0; used under Apache-2.0) |
| maplibre-gl (map mode; bundles supercluster, earcut, gl-matrix, pbf and the @mapbox helpers) | BSD-3-Clause; helpers ISC, MIT, BSD-2 |

The full licence text of each is in its package under `node_modules/`.

## Server side (not distributed)

Python services: FastAPI, the neo4j driver (Apache-2.0), OpenAI, httpx, Prefect, redis,
OpenTelemetry and arize-phoenix-otel / openinference (Apache-2.0, tracing client only),
pypdf, python-docx and others, all under permissive licences. certifi and tqdm are MPL-2.0 and
used unmodified. text-unidecode (dev-only, not in any image) is used under the Artistic licence.

## Data and fonts

- **Map data and geocoding** © [OpenStreetMap](https://www.openstreetmap.org/copyright)
  contributors, under the Open Database License (ODbL). Timezone data (timezonefinder) derives
  from OpenStreetMap too.
- **Map tiles (map mode):** [OpenFreeMap](https://openfreemap.org), © OpenMapTiles, data ©
  OpenStreetMap contributors (ODbL). The licence line stays visible on the map.
- **Fonts:** Bebas Neue, DM Sans and IBM Plex Mono, SIL Open Font License 1.1, served from our own
  site. Each licence is beside the files, in `frontend/public/fonts/`.
- **Share icons** (WhatsApp, Instagram, Facebook marks on the event card): Simple Icons
  16.31.0, CC0-1.0. The marks stay their owners' trademarks.
- **Genre names and tree:** Wikidata, CC0 (`services/retriever/agent/scripts/genre_tree.json`).
