import { createRoot, type Root } from "react-dom/client";
import { CRCMap, setMapWorkerUrl } from "@climateriskcommons/crc-viz/maps";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url";
import HazardMap, { type HazardMapProps } from "./hazard-map";
import "maplibre-gl/dist/maplibre-gl.css";
import "./styles.css";

// crc-viz 1.0.0-alpha.4 leaves the MapLibre worker and stylesheet to the app. vite.config.ts
// turns the `?worker&url` import into a data: URL, since this bundle is a single script.
setMapWorkerUrl(workerUrl);

type Props = Parameters<typeof CRCMap>[0] & Pick<HazardMapProps, "onVisKey">;

const roots = new WeakMap<Element, Root>();

export function mountHazardMap(el: Element, props: Props) {
  const root = roots.get(el) ?? createRoot(el);
  roots.set(el, root);
  // Only the dashboards follow the map's field picker; other pages keep the stock map.
  const { onVisKey, ...rest } = props;
  root.render(
    onVisKey ? (
      <HazardMap height="100%" onVisKey={onVisKey} {...rest} />
    ) : (
      <CRCMap height="100%" {...rest} />
    ),
  );
}

export function unmountHazardMap(el: Element) {
  roots.get(el)?.unmount();
  roots.delete(el);
}

// Charts share this bundle so a dashboard can show a map and charts together.
export { mountChart, unmountChart } from "./charts";
