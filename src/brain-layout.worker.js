import { layoutGraph } from './brain-layout.js';
self.onmessage=event=>self.postMessage(layoutGraph(event.data.nodes,event.data.edges));
