"use client";

import { useSyncExternalStore } from "react";
import { useSearchParams } from "next/navigation";

const subscribe = () => () => {};
const getHydratedSnapshot = () => true;
const getServerSnapshot = () => false;

export function useHydratedSearchParams() {
  const params = useSearchParams();
  const hydrated = useSyncExternalStore(subscribe, getHydratedSnapshot, getServerSnapshot);
  return hydrated ? params : null;
}
