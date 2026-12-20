import { createContext, useContext } from "react";

// Native dialogs occupy the browser top layer. Their popup portals must stay inside them.
export const OverlayContainerContext = createContext<HTMLElement | null>(null);
export function useOverlayContainer() { return useContext(OverlayContainerContext); }
