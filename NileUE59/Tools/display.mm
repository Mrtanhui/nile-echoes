// Inspect only the target display mode, without a window, power assertion or user input.
#import <AppKit/AppKit.h>
#import <CoreGraphics/CoreGraphics.h>
int main() {
    @autoreleasepool {
        auto id=CGMainDisplayID();
        auto m=CGDisplayCopyDisplayMode(id);
        printf("Main display pixels=%zux%zu refresh=%.1f Hz sleeping=%d online=%d active=%d\\n",
               m?CGDisplayModeGetPixelWidth(m):0,m?CGDisplayModeGetPixelHeight(m):0,
               m?CGDisplayModeGetRefreshRate(m):0.,CGDisplayIsAsleep(id),CGDisplayIsOnline(id),CGDisplayIsActive(id));
        if(m)CGDisplayModeRelease(m);
        return !id;
    }
}
