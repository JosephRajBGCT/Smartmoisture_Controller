# -*- coding: utf-8 -*-
"""
GreenSense Random Forest predictor.
Pure Python 3.5-compatible inference; no scikit-learn/joblib required.
Model file: random_forest_model.bin
"""
import os
import struct
import zlib


class RandomForestPredictor(object):
    _HEADER = 13  # 5-byte magic + two uint32 values
    _NODE = struct.Struct("<iii dd")

    def __init__(self, model_file=None):
        if model_file is None:
            model_file = os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                "random_forest_model.bin"
            )
        with open(model_file, "rb") as handle:
            data = handle.read()

        if data[:5] != b"GSRF1":
            raise ValueError("Unsupported Random Forest model file")

        self.n_trees, self.n_features = struct.unpack("<II", data[5:13])
        if self.n_features != 2:
            raise ValueError("This predictor expects two features")

        self._payload = zlib.decompress(data[self._HEADER:])
        self._trees = []
        offset = 0

        for unused in range(self.n_trees):
            node_count = struct.unpack_from("<I", self._payload, offset)[0]
            offset += 4
            self._trees.append((offset, node_count))
            offset += node_count * self._NODE.size

        if offset != len(self._payload):
            raise ValueError("Model data length validation failed")

    def predict_one(self, temperature, humidity):
        features = (float(temperature), float(humidity))
        total = 0.0

        for tree_offset, node_count in self._trees:
            node_index = 0
            while True:
                if node_index < 0 or node_index >= node_count:
                    raise ValueError("Invalid tree node index")

                left, right, feature, threshold, value = self._NODE.unpack_from(
                    self._payload,
                    tree_offset + node_index * self._NODE.size
                )

                if left == -1 and right == -1:
                    total += value
                    break

                if features[feature] <= threshold:
                    node_index = left
                else:
                    node_index = right

        return total / float(self.n_trees)

    def predict(self, rows):
        return [self.predict_one(row[0], row[1]) for row in rows]
