if (/^#(?:daily|search|storage|patents|subjects(?:\/[a-z0-9-]+)?)$/.test(location.hash)) {
  location.replace("./agent" + location.search + location.hash);
}
