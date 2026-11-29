import * as React from "react";

/**
 * Modal for confirmations and short focused forms.
 * @startingPoint section="Feedback" subtitle="Modal de confirmação sobre o backdrop" viewport="700x380"
 */
export interface DialogProps extends React.HTMLAttributes<HTMLDivElement> {
  open?: boolean;
  title?: React.ReactNode;
  description?: React.ReactNode;
  actions?: React.ReactNode;
  onClose?: () => void;
  width?: number;
  children?: React.ReactNode;
}
export declare function Dialog(props: DialogProps): JSX.Element;
