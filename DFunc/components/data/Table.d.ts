import * as React from "react";

export interface TableColumn<T = any> {
  key: string;
  header: React.ReactNode;
  align?: "left" | "right" | "center";
  /** Renders the cell in the mono face with tabular figures. */
  numeric?: boolean;
  wrap?: boolean;
  render?: (row: T) => React.ReactNode;
}

/**
 * Data table with a 2px navy header rule and hairline row rules. Numeric
 * columns render in IBM Plex Mono with tabular figures.
 * @startingPoint section="Data" subtitle="Tabela de dados com colunas numéricas" viewport="700x300"
 */
export interface TableProps extends React.HTMLAttributes<HTMLDivElement> {
  columns: TableColumn[];
  rows: any[];
  dense?: boolean;
  zebra?: boolean;
  caption?: React.ReactNode;
}
export declare function Table(props: TableProps): JSX.Element;
