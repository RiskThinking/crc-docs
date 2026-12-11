import { useEffect } from "react";
import {
  CRCMapView,
  ConfigControl,
  useCRCMapState,
  type CRCMapProps,
} from "@climateriskcommons/crc-viz/maps";

export type HazardMapProps = CRCMapProps & {
  /** Called when someone picks another "colour by" field in the map's own settings. */
  onVisKey?: (layerId: string, visKey: string) => void;
};

/**
 * CRCMap with its settings control over the top right corner, plus a hook the
 * page uses to follow the map: picking a field in the map reports it through
 * `onVisKey`, and when the page sets a new `visKey` on a layer the map's own
 * edit of that field is dropped so the page's value wins.
 */
export default function HazardMap({
  onVisKey,
  uiStyle = "light",
  height = "100%",
  layers,
  controls: _controls,
  controlsPlacement: _placement,
  ...mapProps
}: HazardMapProps) {
  const state = useCRCMapState(uiStyle);
  const { patchEdit } = state;
  const fields = JSON.stringify((layers ?? []).map((l) => [l.id, l.visKey]));

  useEffect(() => {
    for (const layer of layers ?? []) {
      patchEdit(layer.id, {
        visKey: undefined,
        metricLabel: undefined,
        metricUnit: undefined,
        schemeId: undefined,
        colorScheme: undefined,
      });
    }
    // `fields` stands for the layers' ids and colour-by fields.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fields, patchEdit]);

  return (
    <div style={{ display: "flex", flexDirection: "column", width: "100%", height }}>
      <div style={{ position: "relative", flex: "1 1 0", minHeight: 0 }}>
        <CRCMapView
          {...mapProps}
          layers={layers}
          uiStyle={uiStyle}
          height="100%"
          {...state.viewProps}
        />
        <ConfigControl
          uiStyle={state.uiStyle}
          baseMap={state.baseMap}
          onBaseMapChange={(style) => state.setBaseMap(style)}
          layers={state.layers}
          edits={state.edits}
          onLayerEdit={(id, patch) => {
            patchEdit(id, patch);
            if (patch.visKey) onVisKey?.(id, patch.visKey);
          }}
          basemapVisible={state.basemapVisible}
          onBasemapVisibilityChange={state.toggleBasemap}
          onLayerVisibilityChange={state.toggleLayer}
          layout="overlay"
          align="right"
        />
      </div>
    </div>
  );
}
