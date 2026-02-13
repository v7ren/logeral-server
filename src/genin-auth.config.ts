/**
 * GeninAuth config for the dashboard (genin-server).
 * Set NEXT_PUBLIC_AUTH_BASE_URL in .env.local to the same backend as GENIN_BACKEND_URL.
 * When you change protectedPaths, update middleware.ts config.matcher (use getMiddlewareMatcher(geninAuthConfig.protectedPaths)).
 */
import { createGeninAuthConfig } from "genin-auth";

export const geninAuthConfig = createGeninAuthConfig({
  authBaseUrl: process.env.NEXT_PUBLIC_AUTH_BASE_URL || process.env.NEXT_PUBLIC_GENIN_BACKEND_URL,
  protectedPaths: ["/dashboard"],
  signInPath: "/",
  nextParam: "next",
  defaultRedirectAfterLogin: "/dashboard",
  protectedRouteBehavior: "redirect",
});
