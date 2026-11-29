import * as React from "react";

export interface ChartSeries {
  name: string;
  data: number[];
  color?: string;
}

/**
 * Dependency-free SVG plot in the system's series palette (navy first, red
 * second). Line, area or grouped bars.
 * @startingPoint section="Data" subtitle="Gráfico de linha, área ou barras" viewport="700x260"
 */
export interface ChartProps extends React.HTMLAttributes<HTMLElement> {
  type?: "line" | "area" | "bar";
  series: ChartSeries[];
  labels?: string[];
  height?: number;
  yTicks?: number;
  showGrid?: boolean;
  /** Overrides the axis label format; receives the value and the axis range. */
  tickFormat?: (value: number, range: number) => string;
  unit?: React.ReactNode;
}
export declare function Chart(props: ChartProps): JSX.Element;
