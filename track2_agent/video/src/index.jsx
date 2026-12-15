import React from "react";
import { Composition, registerRoot } from "remotion";
import { QwellDashboard, DURATION } from "./Dashboard";

const Root = () => (
  <Composition id="QwellDashboard" component={QwellDashboard} durationInFrames={DURATION}
               fps={30} width={1920} height={1080} />
);

registerRoot(Root);
