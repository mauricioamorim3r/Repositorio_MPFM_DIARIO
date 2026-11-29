import * as React from "react";

/**
 * Inline message tied to the content it concerns — validation results,
 * envelope excursions, stale data warnings.
 * @startingPoint section="Feedback" subtitle="Mensagem inline em quatro tons" viewport="700x220"
 */
export interface AlertProps extends React.HTMLAttributes<HTMLDivElement> {
  tone?: "info" | "normal" | "watch" | "critical";
  title?: React.ReactNode;
  action?: React.ReactNode;
  onDismiss?: () => void;
  children?: React.ReactNode;
}
export declare function Alert(props: AlertProps): JSX.Element;
