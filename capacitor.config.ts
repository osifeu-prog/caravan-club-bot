import type { CapacitorConfig } from '@capacitor/cli';
const config: CapacitorConfig = {
  appId: 'com.caravanclub.il',
  appName: 'Caravan Club Israel',
  webDir: '.',
  server: { url: 'https://caravan.slh-nft.com/', cleartext: false }
};
export default config;
