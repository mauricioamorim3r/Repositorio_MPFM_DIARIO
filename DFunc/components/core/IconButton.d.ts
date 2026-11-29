import * as React from "react";
import { ButtonProps } from "./Button";

/** Square icon-only action; `label` is required and becomes the accessible name. */
export interface IconButtonProps extends Omit<ButtonProps, "children" | "iconLeft" | "iconRight"> {
  label: string;
  children?: React.ReactNode;
}
export declare function IconButton(props: IconButtonProps): JSX.Element;
