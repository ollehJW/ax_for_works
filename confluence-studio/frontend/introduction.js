// Preserve bookmarks that pointed to a workspace view before the /agent route.
if (/^#(?:compose|edit|history|templates(?:\/[^/#?]+)?|marketplace(?:\/\d+)?|admin\/(?:overview|work|tokens|templates))$/.test(location.hash)) {
  location.replace('./agent' + location.search + location.hash);
}
