import * as React from "react";

/**
 * Content surface with an optional kicker/title header and a red top edge for
 * the one card that leads a view.
 * @startingPoint section="Core" subtitle="Superfície de conteúdo com cabeçalho" viewport="700x260"
 */
export interface CardProps extends React.HTMLAttributes<HTMLElement> {
  kicker?: React.ReactNode;
  title?: React.ReactNode;
  action?: React.ReactNode;
  elevation?: "none" | "sm" | "md" | "lg";
  accentEdge?: boolean;
  padding?: string;
  children?: React.ReactNode;
}
export declare function Card(props: CardProps): JSX.Element;
