# OfficeSense — Week 2 Technical Progress Report

**Project:** OfficeSense – AI Video Analytics for Office Spaces  
**Reporting Period:** Week 2
**Date:** 20 November 2026
**Repository:** [OfficeSense on GitHub](https://github.com/niranjana-nest/OfficeSense)  

---

## 1. Overview

During Week 2, development focused on extending the existing OfficeSense video analytics pipeline with multi-object tracking, spatial mapping, and seat occupancy detection.

The implementation builds on the existing video ingestion and inference workflow. Person detections are associated with tracking IDs, mapped to configured office zones and seat polygons, and processed to estimate seat occupancy based on a configurable dwell-time threshold.

The updated pipeline stores frame-level analytics and crowding events in MongoDB. The implementation was integrated with the existing Docker Compose environment and validated through automated tests and an end-to-end video processing run.

Although the core functionality was implemented and integrated successfully, testing also revealed limitations in person detection and tracking consistency. These limitations affect the reliability of downstream seat occupancy estimates and are documented in this report.

## 2. Objectives

The primary objectives for this reporting period were:

- Implement person tracking with tracking IDs.
- Configure office zones and individual seat polygons.
- Map person detections to zones and seats using spatial geometry.
- Implement dwell-time-based seat occupancy tracking.
- Integrate the new functionality into the existing consumer pipeline.
- Persist the resulting analytics and events in MongoDB.
- Validate the implementation through automated tests, static analysis, and Docker-based execution.
- Evaluate the observed tracking performance and identify areas requiring improvement.

## 3. Work Completed

### 3.1 Person Detection and Multi-Object Tracking

The person detection module was extended to support object tracking through Ultralytics YOLO and the ByteTrack tracking algorithm.

The implementation provides:

- Person detection using the existing YOLO model.
- Tracking through the Ultralytics tracking interface.
- Persistent tracking IDs across processed frames within a tracking session.
- Extraction of tracking IDs alongside detection bounding boxes.

This allows detections across consecutive frames to be associated with tracked objects.

Tracking IDs are session-level identifiers and are not associated with employee identities.

### 3.2 Tracking Performance Evaluation and Observed Limitations

Although YOLO-based person detection and ByteTrack integration were successfully implemented, the tracking performance observed during testing was not consistently satisfactory.

During experiments with the recorded office video, limitations were observed in the consistency of person detection and tracking. The resulting tracking output was not sufficiently reliable to treat every detected person as a consistently tracked individual throughout the video.

Some of the observed challenges included:

- Inconsistent person detection across sampled frames.
- Unreliable tracking associations between consecutive frames.
- Multiple detections or tracking IDs being associated with the same seat region.
- Difficulty maintaining reliable spatial associations when people were close to one another or partially occluded.

These issues have a direct impact on downstream processing. Since seat occupancy estimation depends on detections being correctly tracked and mapped to seat polygons, unreliable tracking can result in incorrect or fluctuating occupancy states.

The current implementation therefore establishes a functional tracking baseline, but its tracking accuracy has not yet been validated sufficiently for production use.

**Planned improvements:**

1. Evaluate alternative tracking algorithms, including BoT-SORT.
2. Experiment with tracker configuration parameters such as confidence thresholds, matching thresholds, and track buffer settings.
3. Investigate whether observed errors originate primarily from missed detections, inaccurate bounding boxes, or tracker association failures.
4. Compare tracking output against manually verified observations from the recorded test video.
5. Re-evaluate seat occupancy accuracy after improving tracking consistency.

### 3.3 Zone and Seat Polygon Configuration

Camera-specific spatial configuration was implemented using JSON files.

For the test camera (`test-camera-01`), the configuration contains:

- One office zone: `open_plan_office`.
- Eight individually identified seat polygons (`seat_01` to `seat_08`).

The seat polygons were annotated using a reference frame extracted from the recorded office video.

Supporting scripts were added to:

- Annotate seat polygons.
- Validate polygon configurations.
- Check for overlapping seat polygons.
- Visualise detection-to-zone mapping.

The configuration loader validates the camera ID, polygon structure, required fields, and polygon geometry using Shapely.

### 3.4 Spatial Mapping

A spatial mapping module was implemented using Shapely.

The mapper determines whether a person detection belongs to a configured zone or seat.

The bottom-centre point of each detection bounding box is used as an approximation of the person's ground position.

The mapping process:

1. Extracts the bottom-centre position from the detection bounding box.
2. Checks the position against configured zone polygons.
3. Checks the position against configured seat polygons.
4. Adds the resulting position, zone IDs, and seat IDs to the detection metadata.

Polygon boundary points are included in the mapping operation.

This implementation provides the spatial information required for zone-level and seat-level occupancy analysis.

### 3.5 Seat Occupancy Tracking

A seat occupancy tracking module was implemented to estimate whether a configured seat is occupied.

The tracker uses:

- Detection tracking IDs.
- Seat polygon assignments.
- A configurable dwell-time threshold.
- A grace period to handle brief detection gaps.

The current default dwell-time threshold is **3 seconds**, with a **2-second grace period**.

A seat is marked occupied when a tracked person remains associated with its polygon for the required duration.

The occupancy result includes the seat state and dwell-time information.

The reliability of this result is dependent on the quality of person detection, tracking continuity, and spatial mapping.

### 3.6 Consumer Pipeline Integration

The new tracking and spatial mapping functionality was integrated into `scripts/run_consumer.py`.

The updated consumer:

1. Receives sampled video frames through Redis Streams.
2. Runs person detection and tracking.
3. Maps detections to configured zones and seats.
4. Calculates zone-level people counts.
5. Updates seat occupancy states.
6. Constructs frame-level result documents.
7. Stores analytics in MongoDB.
8. Stores crowding events when configured thresholds are met.
9. Acknowledges processed messages after persistence.

Camera configurations and seat occupancy tracker instances are cached per camera during processing.

The frame result documents include camera metadata, timestamps, frame numbers, model information, people counts, zone counts, seat states, seat summaries, and detection metadata.

### 3.7 Docker Integration

The Docker configuration was updated to support the new implementation.

Changes include:

- Copying the camera configuration directory into the Docker image.
- Mounting the zone configuration into the consumer container.
- Updating the test video path to use the compatible reference video.
- Retaining the Redis-based producer-consumer architecture.

The end-to-end workflow was executed successfully using Docker Compose.

## 4. Technical Architecture

The updated processing flow is:

```text
Recorded Office Video
        |
        v
   Video Producer
        |
        v
    Redis Streams
        |
        v
   Video Consumer
        |
        v
 YOLO Person Detection
        |
        v
 ByteTrack Object Tracking
        |
        v
    Spatial Mapping
   (Zones and Seats)
        |
        v
 Seat Occupancy Tracking
        |
        v
    MongoDB Storage
        |
        +------> Frame Results
        |
        +------> Crowding Events
```

**Technologies used:**

| Component | Technology |
|---|---|
| Programming language | Python |
| Computer vision | OpenCV |
| Person detection | Ultralytics YOLO |
| Object tracking | ByteTrack |
| Spatial geometry | Shapely |
| Message queue | Redis Streams |
| Database | MongoDB |
| Containerisation | Docker and Docker Compose |
| Testing | pytest |
| Static analysis | Ruff |

## 5. Testing and Validation

### 5.1 Automated Tests

The automated test suite was executed successfully.

| Metric | Result |
|---|---:|
| Total tests passed | 53 |
| Tests failed | 0 |
| Execution time | 2.62 seconds |

The tests cover the existing application functionality and the implemented spatial mapping and seat occupancy logic.

### 5.2 Static Analysis

Ruff was executed against the project source, test, and script directories.

Command:

```bash
ruff check src/ tests/ scripts/
```

**Result:** All checks passed.

Minor lint issues discovered during CI validation were corrected, including import ordering, unused imports, and complexity-rule handling for the experimental visualisation function.

### 5.3 Configuration Validation

The seat configuration validation scripts were executed successfully.

Validation included:

- Checking all eight seat polygons.
- Verifying polygon geometry.
- Checking for overlapping seat polygons.
- Running synthetic detection-to-zone and detection-to-seat mapping tests.

The synthetic mapping checks passed.

### 5.4 End-to-End Integration Test

The Docker Compose pipeline was executed using the recorded office video.

Observed results:

- 20 sampled frames were published by the producer.
- The consumer successfully processed all 20 frames.
- Person detections and tracking information were generated.
- Zone and seat mappings were performed.
- Seat occupancy summaries were generated.
- Frame results were persisted in MongoDB.
- A crowding event was generated and stored.

The final processed frame reported 7 detected people and 2 occupied seats out of 8 configured seats.

Successful execution confirms that the pipeline components are integrated. However, successful processing does not establish the accuracy of the detection, tracking, or occupancy estimates. Further validation is required.

### 5.5 Continuous Integration

The implementation was pushed to the GitHub `main` branch.

The initial CI run identified Ruff violations across several scripts. These were corrected in a follow-up commit.

The subsequent GitHub Actions workflow completed successfully, with the Ruff check passing.

**Latest commit:** `fe7d0ea`  
**CI status:** Successful.

## 6. Limitations and Outstanding Work

The current implementation represents a substantial part of the tracking, zone mapping, and seat occupancy milestone. However, some of the planned Phase 2 functionality remains outstanding.

| Requirement | Current status |
|---|---|
| Person tracking with session-level IDs | Implemented; accuracy requires improvement |
| Zone and seat polygon configuration | Implemented |
| Detection-to-zone and detection-to-seat mapping | Implemented |
| Dwell-time-based seat occupancy | Implemented; dependent on tracking reliability |
| MongoDB frame-level result persistence | Implemented |
| Crowding event persistence | Implemented |
| Hourly and daily occupancy time-series aggregation | Pending |
| REST API for configuration, metrics, events, and health | Pending |
| Dashboard and occupancy trend visualisation | Pending |
| Allocated versus unallocated seat utilisation | Pending |
| Meeting-room booking versus actual usage analysis | Pending |

Additional technical limitations:

- Detection bottom-centre coordinates are used as an approximation of a person's ground position; actual foot-point or pose estimation is not implemented.
- Person detection and tracking are not consistently reliable in the current test video.
- Tracking interruptions or ID changes can affect dwell-time calculations.
- The current seat assignment logic selects the first associated track when multiple tracks map to the same seat.
- Seat occupancy has not yet been validated against a labelled ground-truth dataset.
- The current implementation does not provide a complete seat allocation or meeting-room utilisation analysis.

## 7. Next Steps

The following activities are planned for subsequent development:

1. Improve person detection and tracking consistency through tracker evaluation and configuration.
2. Validate tracking output against manually verified observations.
3. Improve spatial mapping and evaluate seat occupancy accuracy.
4. Implement time-series aggregation for zone and seat metrics.
5. Develop REST endpoints for configuration, metrics, events, and system health.
6. Implement dashboard visualisations for occupancy trends and utilisation.
7. Extend seat utilisation analysis to account for seat allocation.
8. Investigate meeting-room capacity and booking integration.

## 8. Conclusion

Week 2 established the core tracking and spatial analytics functionality required for the next stage of OfficeSense.

The system now supports person detection and tracking, configurable zone and seat mapping, dwell-time-based seat occupancy estimation, and persistence of analytics and crowding events through the existing Docker-based pipeline.

The implementation was validated through 53 passing automated tests, successful static analysis, polygon validation, and a successful end-to-end Docker execution.

Testing also exposed limitations in detection and tracking consistency. These issues affect the reliability of downstream occupancy estimates and have been identified as an important area for further improvement.

Further development is required to improve tracking accuracy and complete the time-series aggregation, REST API, and dashboard components outlined in the Phase 2 delivery plan.