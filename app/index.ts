import { registerRootComponent } from 'expo';

import App from './App';
import { createElement } from 'react';
import { DiagnosticsRoot } from './src/DiagnosticsRoot';

// registerRootComponent calls AppRegistry.registerComponent('main', () => App);
// It also ensures that whether you load the app in Expo Go or in a native build,
// the environment is set up appropriately
registerRootComponent(() => createElement(DiagnosticsRoot, null, createElement(App)));
