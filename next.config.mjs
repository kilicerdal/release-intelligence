const apiPort = Number(process.env.RI_API_PORT || 8114);
if (!Number.isInteger(apiPort) || apiPort < 1 || apiPort > 65535) {
  throw new Error("Invalid RI_API_PORT");
}

export default {
  devIndicators: false,
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `http://127.0.0.1:${apiPort}/:path*`,
      },
    ];
  },
};
