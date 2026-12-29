// Local Mac WebKit compatibility test of the distributed player guide.
// It never shows a window, opens no other app, and only loads the local guide.
#import <Cocoa/Cocoa.h>
#import <WebKit/WebKit.h>
#include <cstdio>
#include <cstdlib>

static NSString *source = @(R"JS(
const q=(s)=>document.querySelector(s), all=(s)=>Array.from(document.querySelectorAll(s));
const check=(cond,label)=>{if (!cond) throw Error(label)};
const dimension=()=>{
  const max=document.documentElement.scrollWidth, viewport=document.documentElement.clientWidth;
  check(viewport>=320 && max<=viewport+1, 'width '+viewport+' actual '+max);
  return viewport;
};
let phase='geometry';
const finish=async()=>{
const width=dimension();
check(all('img').length && window.NILE && !!window.NILE.tests, 'script');
check(all('.strip article').length===4 && all('#runs tr').length===6, 'data');
phase='assets';
for(const im of all('img')) im.loading='eager';
const decoded=async(nodes)=>{await Promise.all(nodes.map(im=>im.decode()));check(nodes.every(im=>im.naturalWidth),'image');};
await decoded(all('img'));
phase='scenes';
for(const b of all('#source button')){
  b.click();
  for(const p of all('.places button')){
    p.click();
    await decoded([q('#left'),q('#right')]);
    check(q('#right').naturalWidth===1920,'source');
  }
}
phase='people';
for(const c of all('.names button')){
  c.click();
  await decoded(all('.portraits img'));
}
phase='charts';
all('#test-groups button')[1].click();
check(q('#runs td').textContent==='夜间驾驶舱','route');
q('#arrivals').open=true;
for(const c of all('#cross-group button')){
  c.click();
  check(all('.cross-row').length===2, 'data bars');
  dimension();
}
q('.traces').open=true; all('#plot-groups button')[1].click();
check(all('#chart svg rect').length===162, 'trace');
const dock=q('#dock-video');
const measure = (v) => new Promise((resolve,reject)=>{
  v.muted=true;
  const info=()=>resolve([v.videoWidth,v.videoHeight,Math.round(v.duration*60)]);
  if(v.readyState>=1) return info();
  v.addEventListener('loadedmetadata',info,{once:true});
  v.addEventListener('error',()=>reject(Error(v.id+' video error '+v.error.code)),{once:true});
  v.preload='metadata';
  v.load();
});
phase='dock';
q('#dock-test').open=true;
const pair=await measure(dock);
check(pair.join(',')==='1920,540,330','dock '+pair);
q('#dock-prev').click();
check(Math.abs(dock.currentTime-255/60)<.015,'seek '+dock.currentTime);
dimension();
let film=[];
if(full) {
  phase='movie';
  const player=q('#film');
  check(all('#jumps button').length===6,'chapters');
  const popup=q('dialog');
  popup.showModal();
  film=await measure(player);
  check(film.join(',')==='1920,1080,3046','movie '+film);
  check(popup.getBoundingClientRect().width<=width+1,'dialog');
  popup.close();
}
return {width:width,images:all('img').length,controls:all('button').length,dock:pair,movie:film};
};
return await Promise.race([finish(),new Promise((_,reject)=>setTimeout(()=>reject(Error('timeout during '+phase+' '+all('video').map(v=>[v.readyState,v.networkState,v.error?.code||0].join('/')).join(' '))),20000))]);
)JS");

static void error(NSString *msg) {
    fprintf(stderr,"Guide: %s\n",msg.UTF8String);
    exit(1);
}
static void fail(NSError *err) {
    error([NSString stringWithFormat:@"%@ %@",err.localizedDescription,err.userInfo[@"WKJavaScriptExceptionMessage"] ?: @""]);
}
@interface GuideCheck : NSObject <WKNavigationDelegate>
@property(strong) WKWebView *page;
@property(strong) NSWindow *host;
@property(strong) NSURL *root;
@property(strong) NSURL *report;
@property(strong) NSMutableArray *results;
@property(strong) NSArray<NSNumber*> *sizes;
@property BOOL full;
- (void)run;
@end
@implementation GuideCheck
- (void)run {
    NSUInteger index=self.results.count;
    if(index>=self.sizes.count) {
        NSError *err=nil;
        NSData *data=[NSJSONSerialization dataWithJSONObject:@{@"checks":self.results,@"full":@(self.full)}
              options:NSJSONWritingPrettyPrinted | NSJSONWritingSortedKeys error:&err];
        if(!data || ![data writeToURL:self.report options:NSDataWritingAtomic error:&err])fail(err);
        exit(0);
    }
    WKWebViewConfiguration *config=[WKWebViewConfiguration new];
    config.websiteDataStore=WKWebsiteDataStore.nonPersistentDataStore;
    // This view stays hidden for its entire lifetime.
    if (@available(macOS 14.0,*)) config.preferences.inactiveSchedulingPolicy=WKInactiveSchedulingPolicyNone;
    // Metadata checks only. No media playback or system audio access.
    config.mediaTypesRequiringUserActionForPlayback=WKAudiovisualMediaTypeNone;
    NSRect frame=NSMakeRect(0,0,self.sizes[index].intValue,920);
    self.page=[[WKWebView alloc] initWithFrame:frame configuration:config];
    self.host=[[NSWindow alloc] initWithContentRect:frame styleMask:NSWindowStyleMaskBorderless backing:NSBackingStoreBuffered defer:YES];
    self.host.contentView=self.page;
    if(self.host.isVisible)error(@"Unexpected visible host");
    self.page.navigationDelegate=self;
    [self.page loadFileURL:[self.root URLByAppendingPathComponent:@"从这里开始.html"] allowingReadAccessToURL:self.root];
}
- (void)webView:(WKWebView*)view decidePolicyForNavigationAction:(WKNavigationAction*)a decisionHandler:(void (^)(WKNavigationActionPolicy))reply {
    if(!a.request.URL.fileURL){ reply(WKNavigationActionPolicyCancel);error(@"Unexpected navigation"); }
    reply(WKNavigationActionPolicyAllow);
}
- (void)webView:(WKWebView*)view didFailNavigation:(WKNavigation*)n withError:(NSError*)err { fail(err); }
- (void)webView:(WKWebView*)view didFailProvisionalNavigation:(WKNavigation*)n withError:(NSError*)err { fail(err); }
- (void)webView:(WKWebView*)view didFinishNavigation:(WKNavigation*)n {
    printf("Loaded %d points.\n",self.sizes[self.results.count].intValue);fflush(stdout);
    [view callAsyncJavaScript:source arguments:@{@"full":@(self.full)} inFrame:nil inContentWorld:WKContentWorld.pageWorld
       completionHandler:^(id result,NSError *err) {
          if(err)fail(err);
          if(![result isKindOfClass:NSDictionary.class])error(@"No result");
          if([result[@"width"] intValue]!=self.sizes[self.results.count].intValue)error([result description]);
          [self.results addObject:result];
          printf("PASS macOS WebKit %d points with %d images and %d controls.\n",
              [result[@"width"] intValue],[result[@"images"] intValue],[result[@"controls"] intValue]);fflush(stdout);
          self.page.navigationDelegate=nil;self.page=nil;
          dispatch_async(dispatch_get_main_queue(),^{[self run];});
       }];
}
@end
int main(int argc,char **argv) {
    @autoreleasepool {
        if(argc<3 || argc>4) return 64;
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyProhibited];
        GuideCheck *job=[GuideCheck new];
        job.root=[NSURL fileURLWithPath:@(argv[1]) isDirectory:YES];
        job.report=[NSURL fileURLWithPath:@(argv[2])];
        job.sizes=@[@390,@834,@1366,@1728];
        job.full=(argc==3);
        job.results=[NSMutableArray array];
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW,120*NSEC_PER_SEC),dispatch_get_main_queue(),^{
            error(@"Timed out");
        });
        dispatch_async(dispatch_get_main_queue(),^{[job run];});
        [NSApp run];
    }
    return 1;
}
