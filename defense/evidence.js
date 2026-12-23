// Generated offline from the listed study files.
const study = {
  "provenance": {
    "experiments/evidence-v4-full/run.json": "716b753c3d7afe370383a501797dd4533c671bb0e486edfa0720234811e8022d",
    "experiments/evidence-v4-full/decisions.json": "9df2bae66c76308aee3d5c7bc091f652c3f60b6951a8ca4964a29d7af288ac0c",
    "ml/models/unit_cycle_metrics.json": "01b77c458b76ab1c55ae836363d2914a8e1406cce64209e681510b40394d061b",
    "docs/verification/http.json": "d670c3e1cb50eebf9e0eac808bc107dbd6f2923b6e1d08bc40d11d274d320764",
    "experiments/calibration-v4-full.json": "3173f49e262a17b70672ce89beca9cf73f896a58b2f6f9bdf57d0ae54f81e58f",
    "experiments/evidence-v4-full/summary.csv": "a5dcc8c14c7129a61016c136ed437b54d40bd63d174497904f2beb04239427dd",
    "experiments/evidence-v4-full/coverage.csv": "92822f0f3a73dcab3003846988cc3a1861e820fe76e388671ab0c6298f335bd0",
    "experiments/evidence-v4-full/inputs.csv": "414a6d807dac25eb92de0a6aa5b0bebfdabc57059d0ea1e29738474c86042120",
    "experiments/evidence-v4-full/orders.csv": "4d68fe99c80ec863842cf3b266de12c608476b88d0c119fd6c515a0f2270cfaf",
    "docs/verification/catalog.csv": "578dbce4ae31fa49d22bfd67b5ad174f5d51a31391406fdcb3ff0f173f548bff"
  },
  "folder": "experiments/evidence-v4-full",
  "scenarios": {
    "low_normal": {
      "load": 70,
      "disruptions": "normal",
      "methods": {
        "twin": [
          0.8125,
          0.596
        ],
        "B1": [
          2.095833333333333,
          0.8433333333333334
        ],
        "B2": [
          1.3485,
          0.33316666666666667
        ]
      },
      "policies": {
        "mean": [
          1.2126666666666666,
          0.5956666666666667
        ],
        "p80": [
          1.216,
          0.596
        ],
        "p90": [
          1.2101666666666666,
          0.6086666666666667
        ]
      },
      "example": {
        "quantity": 3,
        "finish": "painted",
        "queue": 1,
        "accepted": "2027-05-31",
        "actual": "2027-06-03",
        "order_id": "SYN-9639021801246367659-000134",
        "twin": "2027-06-02",
        "B1": "2027-06-07",
        "B2": "2027-06-02"
      }
    },
    "low_high": {
      "load": 70,
      "disruptions": "high",
      "methods": {
        "twin": [
          0.9986666666666667,
          0.5641666666666667
        ],
        "B1": [
          2.1765,
          0.7968333333333334
        ],
        "B2": [
          1.7421666666666666,
          0.29133333333333333
        ]
      },
      "policies": {
        "mean": [
          1.4923333333333333,
          0.5638333333333333
        ],
        "p80": [
          1.489,
          0.5641666666666667
        ],
        "p90": [
          1.4745,
          0.5795
        ]
      },
      "example": {
        "quantity": 3,
        "finish": "painted",
        "queue": 1,
        "accepted": "2027-05-31",
        "actual": "2027-06-03",
        "order_id": "SYN-9639021801246367659-000134",
        "twin": "2027-06-02",
        "B1": "2027-06-07",
        "B2": "2027-06-02"
      }
    },
    "medium_normal": {
      "load": 85,
      "disruptions": "normal",
      "methods": {
        "twin": [
          1.1426666666666667,
          0.534
        ],
        "B1": [
          2.6525000000000003,
          0.6008333333333333
        ],
        "B2": [
          2.8988333333333336,
          0.17816666666666667
        ]
      },
      "policies": {
        "mean": [
          1.7008333333333334,
          0.5343333333333333
        ],
        "p80": [
          1.7035,
          0.534
        ],
        "p90": [
          1.674,
          0.5568333333333333
        ]
      },
      "example": {
        "quantity": 4,
        "finish": "painted",
        "queue": 6,
        "accepted": "2027-05-12",
        "actual": "2027-05-17",
        "order_id": "SYN-12284896020013838442-000149",
        "twin": "2027-05-17",
        "B1": "2027-05-19",
        "B2": "2027-05-17"
      }
    },
    "medium_high": {
      "load": 85,
      "disruptions": "high",
      "methods": {
        "twin": [
          1.4178333333333333,
          0.49266666666666664
        ],
        "B1": [
          3.272666666666667,
          0.6335
        ],
        "B2": [
          3.737,
          0.14650000000000002
        ]
      },
      "policies": {
        "mean": [
          2.1258333333333335,
          0.49133333333333334
        ],
        "p80": [
          2.139,
          0.49266666666666664
        ],
        "p90": [
          2.0765,
          0.5171666666666667
        ]
      },
      "example": {
        "quantity": 4,
        "finish": "painted",
        "queue": 8,
        "accepted": "2027-05-12",
        "actual": "2027-05-28",
        "order_id": "SYN-12284896020013838442-000149",
        "twin": "2027-05-20",
        "B1": "2027-05-20",
        "B2": "2027-05-17"
      }
    },
    "high_normal": {
      "load": 95,
      "disruptions": "normal",
      "methods": {
        "twin": [
          1.8298333333333334,
          0.4681666666666667
        ],
        "B1": [
          7.3375,
          0.8223333333333332
        ],
        "B2": [
          5.987833333333333,
          0.08966666666666666
        ]
      },
      "policies": {
        "mean": [
          2.761833333333333,
          0.46266666666666667
        ],
        "p80": [
          2.7608333333333333,
          0.4681666666666667
        ],
        "p90": [
          2.687,
          0.49666666666666665
        ]
      },
      "example": {
        "quantity": 3,
        "finish": "painted",
        "queue": 20,
        "accepted": "2027-04-23",
        "actual": "2027-05-13",
        "order_id": "SYN-5675737318746245690-000151",
        "twin": "2027-05-11",
        "B1": "2027-05-18",
        "B2": "2027-04-29"
      }
    },
    "high_high": {
      "load": 95,
      "disruptions": "high",
      "methods": {
        "twin": [
          2.3275,
          0.41983333333333334
        ],
        "B1": [
          8.886333333333333,
          0.8198333333333333
        ],
        "B2": [
          7.748333333333333,
          0.06016666666666667
        ]
      },
      "policies": {
        "mean": [
          3.496,
          0.4131666666666667
        ],
        "p80": [
          3.5035,
          0.41983333333333334
        ],
        "p90": [
          3.3955,
          0.44516666666666665
        ]
      },
      "example": {
        "quantity": 3,
        "finish": "painted",
        "queue": 22,
        "accepted": "2027-04-23",
        "actual": "2027-05-14",
        "order_id": "SYN-5675737318746245690-000151",
        "twin": "2027-05-13",
        "B1": "2027-05-21",
        "B2": "2027-04-29"
      }
    }
  },
  "paired": 30,
  "cases": 200,
  "levels": {
    "H1": 6,
    "H2": 0
  },
  "complete": true,
  "latency": {
    "scope": "Local loopback HTTP, temporary SQLite, empty confirmed queue, includes JSON and persistence",
    "command": "python backend/tests/run_http.py --benchmark",
    "requests": 200,
    "units_per_order": "1 to 6",
    "simulations_per_request": 200,
    "first_seconds": 0.9831989000012982,
    "mean_seconds": 0.06876272349985811,
    "p95_seconds": 0.09492039999895496,
    "max_seconds": 0.9831989000012982,
    "http_total_seconds": 13.752544699971622,
    "reported_estimator_total_seconds": 10.45666,
    "share_within_ten_seconds": 1.0,
    "separate_1000_painted_chairs_seconds": 6.830949100003636
  },
  "calibration": {
    "days": 3,
    "overall": {
      "mean": {
        "n": 18000,
        "on_time_share": 0.5091666666666667,
        "mae_calendar_days": 2.2094444444444443,
        "signed_lateness_days": 1.2702222222222221
      },
      "p80": {
        "n": 18000,
        "on_time_share": 0.5118333333333334,
        "mae_calendar_days": 2.207777777777778,
        "signed_lateness_days": 1.292,
        "coverage_minus_nominal": -0.2881666666666667,
        "pinball_loss_80": 1.491488888888889
      },
      "p90": {
        "n": 18000,
        "on_time_share": 0.5329444444444444,
        "mae_calendar_days": 2.161277777777778,
        "signed_lateness_days": 1.109611111111111,
        "coverage_minus_nominal": -0.3670555555555556
      },
      "p80_plus_buffer": {
        "n": 18000,
        "on_time_share": 0.8115555555555556,
        "mae_calendar_days": 3.029,
        "signed_lateness_days": -1.708,
        "coverage_minus_nominal": 0.011555555555555541,
        "pinball_loss_80": 1.0021000000000002
      }
    },
    "high_high": {
      "mean": {
        "n": 3000,
        "on_time_share": 0.409,
        "mae_calendar_days": 3.6526666666666667,
        "signed_lateness_days": 2.474
      },
      "p80": {
        "n": 3000,
        "on_time_share": 0.414,
        "mae_calendar_days": 3.65,
        "signed_lateness_days": 2.464,
        "coverage_minus_nominal": -0.38600000000000007,
        "pinball_loss_80": 2.5642
      },
      "p90": {
        "n": 3000,
        "on_time_share": 0.43833333333333335,
        "mae_calendar_days": 3.5403333333333333,
        "signed_lateness_days": 2.187666666666667,
        "coverage_minus_nominal": -0.46166666666666667
      },
      "p80_plus_buffer": {
        "n": 3000,
        "on_time_share": 0.6636666666666666,
        "mae_calendar_days": 3.698,
        "signed_lateness_days": -0.536,
        "coverage_minus_nominal": -0.13633333333333342,
        "pinball_loss_80": 1.6882000000000001
      }
    },
    "high_normal": {
      "mean": {
        "n": 3000,
        "on_time_share": 0.443,
        "mae_calendar_days": 3.0516666666666667,
        "signed_lateness_days": 1.8483333333333334
      },
      "p80": {
        "n": 3000,
        "on_time_share": 0.45166666666666666,
        "mae_calendar_days": 3.0493333333333332,
        "signed_lateness_days": 1.8513333333333333,
        "coverage_minus_nominal": -0.3483333333333334,
        "pinball_loss_80": 2.0800666666666667
      },
      "p90": {
        "n": 3000,
        "on_time_share": 0.48133333333333334,
        "mae_calendar_days": 2.9553333333333334,
        "signed_lateness_days": 1.5873333333333333,
        "coverage_minus_nominal": -0.4186666666666667
      },
      "p80_plus_buffer": {
        "n": 3000,
        "on_time_share": 0.7173333333333334,
        "mae_calendar_days": 3.3906666666666667,
        "signed_lateness_days": -1.1486666666666667,
        "coverage_minus_nominal": -0.08266666666666667,
        "pinball_loss_80": 1.3507333333333333
      }
    },
    "low_high": {
      "mean": {
        "n": 3000,
        "on_time_share": 0.5673333333333334,
        "mae_calendar_days": 1.4793333333333334,
        "signed_lateness_days": 0.7766666666666666
      },
      "p80": {
        "n": 3000,
        "on_time_share": 0.5666666666666667,
        "mae_calendar_days": 1.4673333333333334,
        "signed_lateness_days": 0.8066666666666666,
        "coverage_minus_nominal": -0.2333333333333334,
        "pinball_loss_80": 0.9756666666666668
      },
      "p90": {
        "n": 3000,
        "on_time_share": 0.582,
        "mae_calendar_days": 1.459,
        "signed_lateness_days": 0.7083333333333334,
        "coverage_minus_nominal": -0.31800000000000006
      },
      "p80_plus_buffer": {
        "n": 3000,
        "on_time_share": 0.8886666666666667,
        "mae_calendar_days": 2.731333333333333,
        "signed_lateness_days": -2.1933333333333334,
        "coverage_minus_nominal": 0.08866666666666667,
        "pinball_loss_80": 0.7076666666666667
      }
    },
    "low_normal": {
      "mean": {
        "n": 3000,
        "on_time_share": 0.5886666666666667,
        "mae_calendar_days": 1.3286666666666667,
        "signed_lateness_days": 0.6113333333333333
      },
      "p80": {
        "n": 3000,
        "on_time_share": 0.5903333333333334,
        "mae_calendar_days": 1.3233333333333333,
        "signed_lateness_days": 0.6446666666666667,
        "coverage_minus_nominal": -0.20966666666666667,
        "pinball_loss_80": 0.8550666666666668
      },
      "p90": {
        "n": 3000,
        "on_time_share": 0.6023333333333334,
        "mae_calendar_days": 1.329,
        "signed_lateness_days": 0.541,
        "coverage_minus_nominal": -0.29766666666666663
      },
      "p80_plus_buffer": {
        "n": 3000,
        "on_time_share": 0.916,
        "mae_calendar_days": 2.7493333333333334,
        "signed_lateness_days": -2.3553333333333333,
        "coverage_minus_nominal": 0.11599999999999999,
        "pinball_loss_80": 0.6680666666666668
      }
    },
    "medium_high": {
      "mean": {
        "n": 3000,
        "on_time_share": 0.499,
        "mae_calendar_days": 2.042666666666667,
        "signed_lateness_days": 1.1106666666666667
      },
      "p80": {
        "n": 3000,
        "on_time_share": 0.49933333333333335,
        "mae_calendar_days": 2.057,
        "signed_lateness_days": 1.1503333333333334,
        "coverage_minus_nominal": -0.3006666666666667,
        "pinball_loss_80": 1.3736000000000002
      },
      "p90": {
        "n": 3000,
        "on_time_share": 0.5226666666666666,
        "mae_calendar_days": 2.005333333333333,
        "signed_lateness_days": 0.968,
        "coverage_minus_nominal": -0.3773333333333334
      },
      "p80_plus_buffer": {
        "n": 3000,
        "on_time_share": 0.8183333333333334,
        "mae_calendar_days": 2.8196666666666665,
        "signed_lateness_days": -1.8496666666666666,
        "coverage_minus_nominal": 0.018333333333333313,
        "pinball_loss_80": 0.8549333333333334
      }
    },
    "medium_normal": {
      "mean": {
        "n": 3000,
        "on_time_share": 0.548,
        "mae_calendar_days": 1.7016666666666667,
        "signed_lateness_days": 0.8003333333333333
      },
      "p80": {
        "n": 3000,
        "on_time_share": 0.549,
        "mae_calendar_days": 1.6996666666666667,
        "signed_lateness_days": 0.835,
        "coverage_minus_nominal": -0.251,
        "pinball_loss_80": 1.1003333333333334
      },
      "p90": {
        "n": 3000,
        "on_time_share": 0.571,
        "mae_calendar_days": 1.6786666666666668,
        "signed_lateness_days": 0.6653333333333333,
        "coverage_minus_nominal": -0.32900000000000007
      },
      "p80_plus_buffer": {
        "n": 3000,
        "on_time_share": 0.8653333333333333,
        "mae_calendar_days": 2.785,
        "signed_lateness_days": -2.165,
        "coverage_minus_nominal": 0.06533333333333324,
        "pinball_loss_80": 0.743
      }
    }
  },
  "precision_pass": 36,
  "checked": 40,
  "stage": {
    "test_observations": 56,
    "rf_mae_minutes": 2.994368986356822,
    "group_mean_mae_minutes": 2.9923357142857134
  }
};
