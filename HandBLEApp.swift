import SwiftUI

@main
struct HandBLEApp: App {
    @StateObject private var ble = BLEManager()
    @StateObject private var tracker = VisionHandTracker()
    @StateObject private var classifier = GestureClassifier()

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(ble)
                .environmentObject(tracker)
                .environmentObject(classifier)
                .onAppear {
                    ble.start()
                    tracker.start()
                    tracker.onLandmarks = { lmks, handedness in
                        if let g = classifier.classify(from: lmks, handed: handedness) {
                            ble.send("\(g)#")
                        }
                    }
                }
        }
    }
}
