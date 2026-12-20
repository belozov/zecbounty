import React from "react";
import { Composition, registerRoot } from "remotion";
import { Demo } from "./Demo";
import { FPS, TOTAL } from "./data";

const Root: React.FC = () =>
  React.createElement(Composition, {
    id: "Demo", component: Demo, durationInFrames: TOTAL, fps: FPS, width: 1920, height: 1080,
  });

registerRoot(Root);
