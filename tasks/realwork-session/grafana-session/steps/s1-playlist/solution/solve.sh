#!/bin/bash
mkdir -p /work
cat >> /work/ANSWERS.md <<"MD"
## Request 1
By default the Kubernetes handler: `handler.getPlaylist` of `playlistK8sHandler` (pkg/api/playlist.go:35), because the kubernetesPlaylists flag is on (pkg/services/featuremgmt/registry.go:695).

MD
