import { mkdir,writeFile } from 'node:fs/promises';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { fileURLToPath } from 'node:url';

if(process.platform!=='darwin'){console.log('The desktop companion currently requires macOS.');process.exit(0);}
const exec=promisify(execFile),root=fileURLToPath(new URL('../',import.meta.url));
const app=root+'data/SentinelContext.app/Contents/';await mkdir(app+'MacOS',{recursive:true});
await writeFile(app+'Info.plist','<?xml version="1.0"?><plist version="1.0"><dict><key>CFBundleIdentifier</key><string>ai.sentinel.context</string><key>CFBundleName</key><string>Sentinel Context</string><key>CFBundleExecutable</key><string>SentinelContext</string><key>LSUIElement</key><true/><key>NSAccessibilityUsageDescription</key><string>Sentinel reads the application you return to during a call, locally, to understand its controls and layout.</string></dict></plist>');
await exec('swiftc',['-O','-framework','AppKit','-framework','SwiftUI','-framework','ApplicationServices',root+'native/ContextOrb.swift','-o',app+'MacOS/SentinelContext'],{timeout:120000});
await exec('codesign',['--force','--sign','-','--identifier','ai.sentinel.context',root+'data/SentinelContext.app']);
console.log('Built local context companion and floating fog orb. Reading application controls requires its own Accessibility permission.');
