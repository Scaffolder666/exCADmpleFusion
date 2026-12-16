# Enable Fusion cloud history extraction

The Studio uploads the selected `.f3d` directly from the browser to a transient Autodesk Platform Services (APS) bucket, then submits an Autodesk Fusion Automation work item. The API server never stores the archive in this repository. Temporary OSS objects are deleted after a successful extraction; Autodesk's transient bucket policy also expires objects automatically.

## APS application

Create an APS application with **Client Credentials (2-legged OAuth)** and assign it an APS nickname (for example, `excample-studio`). No callback URL or end-user Autodesk sign-in is required for processing a user-uploaded local archive. Enable these scopes:

```text
code:all data:read data:write data:create bucket:create bucket:read bucket:update bucket:delete
```

In the existing Vercel project `excadmplefusion`, configure these **Production** environment variables (and Preview if desired):

```text
APS_CLIENT_ID=<APS application client ID>
APS_CLIENT_SECRET=<APS application client secret>
```

Enter the secret directly in Vercel's Environment Variables settings. Do not put it in chat, source control, or a public deployment. Redeploy after adding or changing the variables.

The first extraction creates an APS Fusion activity and a client-specific transient bucket. APS Fusion Automation usage is subject to the account's current APS plan, region availability, and activity quota. Uploaded input and generated JSON are removed after a completed extraction.

## Data and validation boundary

The extraction reads the real Fusion timeline, feature properties exposed by the public Fusion API, sketch curves, component/occurrence metadata, and mesh snapshots at timeline positions. Values unavailable through the public API are marked unresolved in the report. The Note view presents the source Fusion operations and their actual snapshots; it does not claim those are executable Blender operations. A later Blender translation must separately validate each operation before it is labeled executable.
