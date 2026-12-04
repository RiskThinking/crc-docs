import { Chart as ChartJS, Ticks } from "chart.js";
import { createRoot, type Root } from "react-dom/client";
import {
  BarLineChart,
  CurveChart,
  DonutChart,
  HistogramChart,
  RidgelineChart,
} from "@climateriskcommons/crc-viz/charts";

// Legend entries that start with an arrow (▲ climbs, ▼ drops) are drawn in their line's colour,
// so the arrow reads like the line. Chart.js draws a legend label in one colour, so the whole
// entry takes it. Other legends are untouched.
const legendLabels = ChartJS.defaults.plugins.legend.labels;
const defaultLabels = legendLabels.generateLabels;
legendLabels.generateLabels = (chart) =>
  defaultLabels(chart).map((item) =>
    /^[▲▼]/.test(item.text) && typeof item.strokeStyle === "string"
      ? { ...item, fontColor: item.strokeStyle }
      : item,
  );

// Number axes that use Chart.js's default tick format (the curve chart's x axis) would show a
// year as "2,030". Switch the thousands separator off. Axes with their own formatter (the
// y axes, which use compact numbers) are untouched.
ChartJS.defaults.scales.linear.ticks.format = { useGrouping: false };

// A log axis labels every tick Chart.js places, so near the right end 80, 90 and 100 collide
// (the curve chart's return periods). Keep the labels that start with 1, 2, 3 or 5.
ChartJS.defaults.scales.logarithmic.ticks.callback = function (value, index, ticks) {
  const lead = String(Number(value)).replace(/^0\.0*/, "")[0];
  return "1235".includes(lead)
    ? Ticks.formatters.logarithmic.call(this, value, index, ticks)
    : "";
};

ChartJS.defaults.scales.logarithmic.ticks.autoSkip = false;
ChartJS.defaults.scales.logarithmic.ticks.maxRotation = 0;

const KINDS = {
  curve: CurveChart,
  bar: BarLineChart,
  donut: DonutChart,
  histogram: HistogramChart,
  ridgeline: RidgelineChart,
} as const;

export type ChartKind = keyof typeof KINDS;

const roots = new WeakMap<Element, Root>();

// Render (or re-render) one chart into `el`. Calling it again with new props
// updates the chart in place, which is how the dashboard controls work.
export function mountChart(el: Element, kind: ChartKind, props: Record<string, unknown>) {
  const Chart = KINDS[kind] as (p: Record<string, unknown>) => React.JSX.Element;
  const root = roots.get(el) ?? createRoot(el);
  roots.set(el, root);
  root.render(<Chart {...props} />);
}

export function unmountChart(el: Element) {
  roots.get(el)?.unmount();
  roots.delete(el);
}
