# Enable Fusion cloud history extraction

The Studio uploads the selected `.f3d` directly from the browser to a transient Autodesk Platform Services (APS) bucket, then submits an Autodesk Fusion Automation work item. The API server never stores the archive in this repository. Temporary OSS objects are deleted after a successful extraction; Autodesk's transient bucket policy also expires objects automatically.

## APS application

Create a dedicated APS application of type **Server-to-Server App** (Client Credentials / 2-legged OAuth). It does not need a callback URL or end-user Autodesk sign-in because Fusion processes the uploaded local archive without a user's Autodesk identity. Enable API access for Fusion Automation and the Data Management/OSS services if the portal asks which APIs the app may call. The Studio assigns a unique APS nickname automatically on the first upload, before it creates any storage resources.

The backend requests these scopes:

```text
code:all data:read data:write data:create bucket:create bucket:read bucket:update bucket:delete
```

In the existing Vercel project `excadmplefusion`, open **Settings → Environment Variables** and add these two variables:

```text
APS_CLIENT_ID=<APS application client ID>
APS_CLIENT_SECRET=<APS application client secret>
```

Set the target to **Production** (add Preview too if you plan to test on preview deployments). Enter the Client Secret directly in Vercel; do not put it in chat, source control, or browser code. Save, then redeploy so the production function receives the new values.

The first extraction creates an APS Fusion activity and a client-specific transient bucket. APS Fusion Automation usage is subject to the account's current APS plan, region availability, and activity quota. Uploaded input and generated JSON are removed after a completed extraction.

## Data and validation boundary

The extraction reads the real Fusion timeline, feature properties exposed by the public Fusion API, sketch curves, component/occurrence metadata, and mesh snapshots at timeline positions. Values unavailable through the public API are marked unresolved in the report. The Note view presents the source Fusion operations and their actual snapshots; it does not claim those are executable Blender operations. A later Blender translation must separately validate each operation before it is labeled executable.
