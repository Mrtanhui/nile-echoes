#pragma once
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct NileBridge NileBridge;

// UTF-8 absolute directories. The save path must be dedicated to this UE build.
// Provide an MTLCommandQueue only when it is the queue used for UE's read pass.
typedef struct NileOptions {
    const char* resources;
    const char* saves;
    void* commandQueue;
    int startSpot;   // 0 = title, 6 = station, 7 = street, 8 = pier, 9 = car
    int quality;     // -1 = saved setting, 0 = fast, 1 = fine, 2 = native
    int muted;       // session-only, never changes volume in Options.plist
    int bare;        // hide the HUD during active play, keep menus
    int targetFPS;   // 0 = user preference, 60 by default
    int background;  // 1 = allow automated routes to run without focus
    void (*progress)(void*,int); // stage changes on the background loader thread
    void* progressContext;
} NileOptions;

typedef struct NileFrame {
    void* texture;   // borrowed id<MTLTexture>, BGRA8Unorm, sample until NileRelease
    void* lease;     // opaque, release exactly once after the GPU read
    uint64_t serial;
    int width;
    int height;
    int sceneWidth;
    int sceneHeight;
    void* cvTexture; // borrowed CVMetalTextureRef for RHICreateTexture2DFromCVMetalTexture
} NileFrame;

typedef struct NileState {
    uint64_t submitted;
    uint64_t completed;
    uint64_t skipped;
    int page;           // title 0, playing 1, dialogue 2, choice 3, pause 5, album 12, casting 13
    int active;         // playing and accepting relative mouse movement
    int era;            // 0 = ancient, 1 = modern
    int day;            // 0 = day, 1 = sunset, 2 = night
    int mode;           // foot 0, car 1, two-wheeler 2, boat 3, cart 4, horse 5
    int hero;
    int chapter;        // 0..8 plus epilogue 9
    int stage;
    int quality;
    int targetFPS;
    int sceneWidth;     // 3D resolution, 0 for a menu-only pass
    int sceneHeight;
    int width;
    int height;
    int firstPerson;
    int reflection;     // street reflection acceleration structure enabled and available
    int bare;
    int wantsExit;
    int wantsFullscreen; // use NileConsumeFullscreen to acknowledge
    int drawCalls;
    int triangles;
    int renderBusy;      // Blender in progress
    int slot;
    int story;           // separate from free exploration
    float gpuMS;         // latest completed 3D + compositing time, not present interval
    float eye[3];        // metres, Z up, source coordinates
    float aim[3];        // unit direction, not a location
    float player[3];
    float fov;           // horizontal, degrees
    float seconds;
    float speed;
    int portraitMode;
    int clean;
    int looking;
    int galleryMode;
    float aperture;
    int photoIndex;
} NileState;
// Return a device-wide allocation counter scoped to Metal resources of this process.
uint64_t NileAllocation(NileBridge* context);
void NileCaptureResult(NileBridge* context,int success);

typedef struct NileLight {
    int era;            // 0 ancient, 1 modern
    float position[3];  // metres, original game axes
    float color[3];     // linear RGB
    float radius;       // attenuation radius, metres
    float energy[3];    // day, sunset, night
} NileLight;
typedef struct NileView {
    float eye[3];
    float aim[3];       // direction, normalized on entry
    float fov;          // horizontal field of view in degrees
} NileView;

enum NileMouseEvent {
    NILE_MOVE=0, NILE_LEFT_DOWN=1, NILE_LEFT_UP=2, NILE_RIGHT_DOWN=3,
    NILE_RIGHT_UP=4, NILE_WHEEL=5, NILE_DRAG=6
};

// Game-thread only except NileAcquire and NileRelease. One live context per process.
// Returns null on failure with a UTF-8 error copied into the supplied buffer.
NileBridge* NileCreate(const NileOptions* options, char* error, int capacity);
void NileDestroy(NileBridge* context);
const char* NileError(NileBridge* context);
// Returns 1 when submitted, 0 when throttled or inactive, and -1 on failure.
int NileTick(NileBridge* context,float dt,int active,int width,int height);
void NileGetState(NileBridge* context,NileState* state);
void NileKey(NileBridge* context,int macKey,int down);
// Top-left normalized cursor. Positive dx is right, positive dy is down.
// For wheel events dy is a signed scroll delta, positive to zoom in.
void NileMouse(NileBridge* context,int event,float u,float v,float dx,float dy);
void NileFocusLost(NileBridge* context);
int NileConsumeFullscreen(NileBridge* context);
void NileJump(NileBridge* context,int spot); // 0 returns to title, preserving progress
void NileSetQuality(NileBridge* context,int quality);
void NileSetTargetFPS(NileBridge* context,int fps);
void NileSetBare(NileBridge* context,int bare);
void NileSetSceneLimit(NileBridge* context,int maxWidth); // 0 = preset only, HUD unaffected
int NileWritePNG(NileBridge* context,const char* path); // last submitted composite, synchronous, diagnostic only
// Use the same six camera / control paths as the original trial. Call before tick.
// route=0..5, localSeconds=0..9. Additional tours 6..11 only run in a QA profile.
// Reset by passing route=-1.
void NileRoute(NileBridge* context,int route,float localSeconds);
// Native UE scene data, copied on entry. Null/zero clears an override.
void NileSetLights(NileBridge* context,const NileLight* lights,int count);
void NileSetView(NileBridge* context,const NileView* view);
void NileSetGallery(NileBridge* context,const NileView* views,int count);
// Test profile (background=1) only. Freezes source simulation at 7 seconds and
// hides HUD. 0 street, 1 river, 2 portrait, 3 night. -1 leaves photo mode.
void NilePhotoSpot(NileBridge* context,int index);
int NileVisibleLights(NileBridge* context); // number of accepted UE lights in latest scene

// ordered=0 returns latest completed image. ordered=1 also allows pending writes
// when the supplied command queue serializes consumption after production.
// Returns 1 on success, 0 if no frame is available. Multiple readers supported.
// A lease outlives the context. Finish all Acquire calls before destroying it.
// Release on the GPU read-completion handler, or after COMMIT of a read on the
// same serialized queue. Retaining the texture alone does not prevent reuse.
int NileAcquire(NileBridge* context,NileFrame* outFrame,int ordered);
void NileRelease(void* lease);
void NileDrain(NileBridge* context);
// Optional local QA. Scene completion is independent of display presentation.
void NileTraceGPU(NileBridge* context);
void NileTraceCues(NileBridge* context);
int NileWriteCues(NileBridge* context,const char* path);
int NileWriteTrace(NileBridge* context,const char* path); // verification / teardown only
// Rolling scene GPU completion intervals in chronological order. This counts
// new frames, independent of how often Unreal samples the same IOSurface.
int NileReadCadence(NileBridge* context,float* intervalsMS,int capacity);

// Optional read-only views valid on the game thread until the next tick.
// Mesh indices are local. Vertex packing is the same 24-byte layout as world.raw.
typedef struct NileObject {
    int key, mesh, visible, castsShadow;
    float transform[12]; // row-major 3x4, metres
    float center[3], radius;
    uint32_t pose[4];
    float values[4];
} NileObject;

typedef struct NileMesh {
    const char* name;
    const char* kind;
    const void* vertices;
    const uint32_t* indices;
    const uint32_t* windows;
    int vertexCount, indexCount, windowCount;
} NileMesh;
int NileObjectCount(NileBridge* context);
int NileGetObject(NileBridge* context,int index,NileObject* object);
int NileGetMesh(NileBridge* context,int mesh,int lod,NileMesh* outMesh);
#ifdef __cplusplus
}
#endif
