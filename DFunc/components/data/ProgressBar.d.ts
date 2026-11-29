import * as React from "react";

/** Linear progress / utilisation bar. */
export interface ProgressBarProps extends React.HTMLAttributes<HTMLDivElement> {
  value?: number;
  max?: number;
  tone?: "accent" | "navy" | "normal" | "watch" | "critical";
  label?: React.ReactNode;
  showValue?: boolean;
  height?: number;
}
export declare function ProgressBar(props: ProgressBarProps): JSX.Element;
