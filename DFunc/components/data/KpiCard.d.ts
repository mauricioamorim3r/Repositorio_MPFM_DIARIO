import * as React from "react";

/**
 * A single measured quantity with its unit, variation and reference note.
 * @startingPoint section="Data" subtitle="Indicador numérico com unidade e variação" viewport="700x150"
 */
export interface KpiCardProps extends React.HTMLAttributes<HTMLDivElement> {
  label: React.ReactNode;
  value: React.ReactNode;
  unit?: React.ReactNode;
  delta?: React.ReactNode;
  deltaTone?: "up" | "down" | "neutral";
  footnote?: React.ReactNode;
  accent?: boolean;
}
export declare function KpiCard(props: KpiCardProps): JSX.Element;
