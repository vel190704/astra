# ADR-009: Sky map on canvas with d3-geo; Plotly only for charts

**Status:** Accepted

## Context
The sky map is a pannable, zoomable planisphere with about 9,000 stars plus constellation
lines. Plotly is not built for that.

## Decision
The sky map uses Canvas 2D with a d3-geo `geoStereographic` projection centred on the
zenith. The server returns positions; the client only projects and draws. Hit-testing
uses a quadtree over projected points. Budget: 60 fps at about 9k stars; profile before
optimising.

Plotly.js is used for charts only: altitude curves, light curves (`scattergl`),
periodograms and phase-folded curves.

## Consequences
- Custom drawing and interaction code for the map.
- Two visualisation libraries, each used where it fits.

## Revisit when
WebGL is needed (more than ~100k objects).
