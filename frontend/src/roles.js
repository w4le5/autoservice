// Home page and navigation links for each role.
export const HOME_BY_ROLE = {
  client: "/client",
  mechanic: "/mechanic",
  admin: "/admin",
};

export const NAV_BY_ROLE = {
  client: [{ to: "/client", label: "Home" }],
  mechanic: [{ to: "/mechanic", label: "Home" }],
  admin: [{ to: "/admin", label: "Home" }],
};

export function homeFor(user) {
  return HOME_BY_ROLE[user?.role] ?? HOME_BY_ROLE.client;
}
